/*
 * 项目名称：多表电商全链路经营诊断、履约归因与口碑监控看板
 * 脚本名称：sql/07_bi_views.sql
 * 脚本用途：构建 4 张面向 Power BI 与 Python 口径联动的标准汇总视图（含 NLP 情绪与根因回写联动）
 * 执行顺序：第 7 步（在 sql/03_data_quality_audit.sql 之后执行；支持重复运行）
 */


/* 一、数据库与字符集配置 */
use olist_ecommerce;                                     -- 切换当前工作数据库
set names utf8mb4;                                       -- 统一会话通信字符集为 utf8mb4


/* 二、视图 1：全站日级订单、履约时效与评分可加总宽表 */
create or replace view vw_bi_daily_orders_sla as
select
    m.order_date,                                    -- 下单日期
    m.order_year_month,                              -- 下单年月（YYYY-MM）
    coalesce(m.customer_state, 'unknown')            as customer_state, -- 客户所在州属代码
    case
        when m.customer_state is null or s.seller_state is null then '未知路线'
        when m.customer_state = s.seller_state then '同州履约'
        else '跨州履约'
    end                                              as delivery_route, -- 同州或跨州物流路线
    coalesce(m.primary_payment_type, 'unknown')      as primary_payment_type, -- 主要支付方式
    count(*)                                         as orders,           -- 订单总笔数
    sum(m.is_delivered)                              as delivered_orders, -- 已签收订单数
    sum(m.is_late_delivery)                          as late_orders,      -- 逾期送达订单数
    sum(m.is_qualified_order)                        as qualified_orders, -- 北极星合格订单数
    round(sum(m.item_gmv), 2)                        as item_gmv,         -- 纯商品销售总额
    round(sum(m.freight_total), 2)                   as freight_total,    -- 运费总额
    round(sum(m.qualified_gmv), 2)                   as qualified_gmv,    -- 北极星合格销售额
    round(sum(m.payment_total), 2)                   as payment_total,    -- 实付总额
    sum(case when m.review_score is not null then 1 else 0 end) as reviewed_orders,   -- 已评价订单数
    sum(case when m.review_score <= 2 then 1 else 0 end)        as bad_review_orders, -- 1 至 2 星差评单数
    sum(case when m.review_score = 5 then 1 else 0 end)         as five_star_orders,  -- 五星好评单数
    sum(coalesce(m.review_score, 0))                 as score_sum,        -- 评分累加和（供加权均分计算）
    sum(coalesce(m.actual_delivery_days, 0))         as delivery_days_sum,-- 配送耗时总天数
    sum(case when m.actual_delivery_days is not null then 1 else 0 end) as delivery_days_cnt, -- 有效配送单分母
    sum(case when m.is_late_delivery = 1 then coalesce(m.delay_days, 0) else 0 end) as late_delay_days_sum, -- 逾期总天数
    sum(case when m.is_late_delivery = 1 and m.delay_days is not null then 1 else 0 end) as late_delay_days_cnt -- 逾期单分母
from vw_orders_master m
left join olist_sellers s
    on m.primary_seller_id = s.seller_id             -- 关联主卖家取得发货州属
group by
    m.order_date,
    m.order_year_month,
    coalesce(m.customer_state, 'unknown'),
    case
        when m.customer_state is null or s.seller_state is null then '未知路线'
        when m.customer_state = s.seller_state then '同州履约'
        else '跨州履约'
    end,
    coalesce(m.primary_payment_type, 'unknown');     -- 保留可加总分子分母以支持看板任意切片聚合


/* 三、视图 2：商品类目日级销售与履约汇总视图（严格按明细行防放大） */
create or replace view vw_bi_category_daily as
select
    m.order_date,                                    -- 下单日期
    m.order_year_month,                              -- 下单年月（YYYY-MM）
    p.category_en,                                   -- 标准化英文商品类目
    coalesce(m.customer_state, 'unknown')            as customer_state, -- 客户所在州属代码
    count(*)                                         as item_cnt,         -- 售出商品总件数
    round(sum(oi.price), 2)                          as item_gmv,         -- 类目纯商品销售总额
    round(
        sum(case when m.is_qualified_order = 1 then oi.price else 0 end),
        2
    )                                                as qualified_gmv,    -- 类目合格商品销售额
    round(sum(oi.freight_value), 2)                  as freight_total,    -- 类目运费总额
    sum(m.is_delivered)                              as delivered_items,  -- 已签收件数
    sum(m.is_late_delivery)                          as late_items,       -- 逾期送达件数
    sum(case when m.review_score is not null then 1 else 0 end) as reviewed_items, -- 已评价件数
    sum(case when m.review_score <= 2 then 1 else 0 end)        as bad_review_items, -- 差评件数
    sum(coalesce(m.review_score, 0))                 as score_sum         -- 评分总和
from olist_order_items oi
inner join vw_orders_master m
    on oi.order_id = m.order_id                      -- 关联主宽表取得订单履约与评分标签
inner join vw_products_cleaned p
    on oi.product_id = p.product_id                  -- 关联清洗后商品表取得英文类目
group by
    m.order_date,
    m.order_year_month,
    p.category_en,
    coalesce(m.customer_state, 'unknown');


/* 四、视图 3：卖家多维经营与风险评分卡视图（供尾部卖家治理排查） */
create or replace view vw_bi_seller_scorecard as
with seller_order_agg as (
    select
        oi.seller_id,                                -- 卖家唯一编号
        oi.order_id,                                 -- 订单唯一编号
        count(*)                                     as items_in_order,   -- 该卖家在该单中的件数
        round(sum(oi.price), 2)                      as seller_order_gmv, -- 该卖家在该单中的销售额
        max(oi.shipping_limit_date)                  as max_ship_limit    -- 该卖家在该单中的最晚发货时限
    from olist_order_items oi
    group by oi.seller_id, oi.order_id               -- 先按（卖家，订单）去重压缩
),
seller_rollup as (
    select
        so.seller_id,                                -- 卖家唯一编号
        coalesce(s.seller_state, 'unknown')          as seller_state,     -- 卖家所在州属
        count(*)                                     as order_cnt,        -- 承接独立订单总数
        sum(so.items_in_order)                       as item_cnt,         -- 售出商品总件数
        round(sum(so.seller_order_gmv), 2)           as seller_gmv,       -- 卖家销售总额
        round(
            sum(case when m.is_qualified_order = 1 then so.seller_order_gmv else 0 end),
            2
        )                                            as qualified_gmv,    -- 卖家合格销售额
        sum(m.is_delivered)                          as delivered_orders, -- 已签收订单数
        sum(m.is_late_delivery)                      as late_orders,      -- 逾期送达订单数
        sum(case when m.order_delivered_carrier_date is not null then 1 else 0 end) as carrier_handed_orders, -- 已交运订单数
        sum(case when m.order_delivered_carrier_date > so.max_ship_limit then 1 else 0 end) as seller_ship_overdue_orders, -- 超时发货单数
        sum(case when m.review_score is not null then 1 else 0 end) as reviewed_orders,   -- 已评单数
        sum(case when m.review_score <= 2 then 1 else 0 end)        as bad_review_orders, -- 差评单数
        sum(coalesce(m.review_score, 0))             as score_sum         -- 评分累计和
    from seller_order_agg so
    inner join vw_orders_master m
        on so.order_id = m.order_id                  -- 关联主宽表取得履约与评价标签
    left join olist_sellers s
        on so.seller_id = s.seller_id                -- 关联卖家州属
    group by so.seller_id, coalesce(s.seller_state, 'unknown')
)
select
    seller_id,                                       -- 卖家唯一编号
    seller_state,                                    -- 卖家州属
    order_cnt,                                       -- 订单总数
    item_cnt,                                        -- 售出件数
    seller_gmv,                                      -- 纯商品销售额
    qualified_gmv,                                   -- 合格销售额
    delivered_orders,                                -- 签收单数
    late_orders,                                     -- 逾期单数
    carrier_handed_orders,                           -- 已交运单数
    seller_ship_overdue_orders,                      -- 卖家超时发货单数
    reviewed_orders,                                 -- 已评单数
    bad_review_orders,                               -- 1 至 2 星差评单数
    score_sum,                                       -- 评分累加和
    round(score_sum * 1.0 / nullif(reviewed_orders, 0), 2) as avg_review_score, -- 平均客户评分
    round(late_orders * 100.0 / nullif(delivered_orders, 0), 2) as late_rate_pct, -- 签收逾期率（%）
    round(bad_review_orders * 100.0 / nullif(reviewed_orders, 0), 2) as bad_review_1_2_pct, -- 差评率（%）
    case
        when order_cnt < 30 then '低单量观察'
        when (bad_review_orders * 100.0 / nullif(reviewed_orders, 0)) >= 25
          or (late_orders * 100.0 / nullif(delivered_orders, 0)) >= 20
        then '高风险'
        when (bad_review_orders * 100.0 / nullif(reviewed_orders, 0)) >= 15
          or (late_orders * 100.0 / nullif(delivered_orders, 0)) >= 12
        then '关注'
        else '健康'
    end                                              as risk_level        -- 卖家风险等级评定
from seller_rollup;


/* 五、视图 4：订单口碑与 NLP 情感/差评归因联动视图（承接 Python 回写结果） */
create or replace view vw_bi_reviews_with_nlp as
select
    r.review_id,                                     -- 评价唯一编号
    r.order_id,                                      -- 关联订单编号
    m.order_date,                                    -- 下单日期
    m.order_year_month,                              -- 下单年月
    coalesce(m.customer_state, 'unknown')            as customer_state,   -- 客户州属
    coalesce(p.category_en, 'unknown')               as category_en,      -- 主商品英文类目
    m.item_gmv,                                      -- 订单纯商品金额
    m.is_delivered,                                  -- 是否签收
    m.is_late_delivery,                              -- 是否逾期送达
    m.delay_days,                                    -- 延迟天数
    r.review_score,                                  -- 原始客户评分（1 至 5 星）
    r.has_text_comment,                              -- 是否有文字评论
    r.review_comment_title,                          -- 评价标题（葡语）
    r.review_comment_message,                        -- 评价正文（葡语）
    n.sentiment_score,                               -- NLP 情绪得分（0 负面 ~ 1 正面，未回写时为空）
    coalesce(n.sentiment_label, '待分析')            as sentiment_label,  -- 情绪标签
    coalesce(n.complaint_reason, '待分类')           as complaint_reason, -- 差评一级根因分类
    coalesce(n.tag_source, '未回写')                 as tag_source        -- 打标来源（规则词典/人工校准）
from vw_order_reviews_latest r
inner join vw_orders_master m
    on r.order_id = m.order_id                       -- 关联主宽表取得订单与物流状态
left join vw_products_cleaned p
    on m.primary_product_id = p.product_id           -- 关联主商品类目
left join olist_review_nlp_enriched n
    on r.review_id = n.review_id
   and r.order_id = n.order_id;                      -- 左连接 NLP 回写结果表实现联动校验


/* 六、视图行数快速核验（确认 4 张 BI 视图均可正常查询出数） */
select 'vw_bi_daily_orders_sla' as view_name, count(*) as row_cnt from vw_bi_daily_orders_sla
union all
select 'vw_bi_category_daily',   count(*) from vw_bi_category_daily
union all
select 'vw_bi_seller_scorecard', count(*) from vw_bi_seller_scorecard
union all
select 'vw_bi_reviews_with_nlp', count(*) from vw_bi_reviews_with_nlp;
