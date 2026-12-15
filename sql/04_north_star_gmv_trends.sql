/*
 * 项目名称：多表电商全链路经营诊断、履约归因与口碑监控看板
 * 脚本名称：sql/04_north_star_gmv_trends.sql
 * 脚本用途：开展北极星指标（合格 GMV）漏损拆解、20 个完整月度趋势、支付结构与类目盈利分析
 * 执行顺序：第 4 步（在 sql/03_data_quality_audit.sql 之后执行；支持重复运行）
 */


/* 一、数据库与字符集配置 */
use olist_ecommerce;                                     -- 切换当前工作数据库
set names utf8mb4;                                       -- 统一会话通信字符集为 utf8mb4


/* 二、查询 1：北极星合格 GMV 漏损结构拆解（GMV 质量桥梁） */
with bucket_summary as (
    select
        case
            when is_qualified_order = 1
                then '1_合格订单（准时且>=4星）'
            when is_delivered = 1 and is_late_delivery = 0
                then '2_准时但低分（<=3星或无评）'
            when is_delivered = 1 and is_late_delivery = 1
                then '3_逾期送达（延迟履约）'
            else '4_未完成履约（取消/在途/缺时间戳）'
        end                                          as order_bucket, -- 订单履约与口碑分层
        count(*)                                     as order_cnt,    -- 该层订单笔数
        round(sum(item_gmv), 2)                      as gmv_brl,      -- 该层纯商品销售总额（雷亚尔）
        round(avg(review_score), 2)                  as avg_review_score -- 该层订单平均评分
    from vw_orders_master
    group by
        case
            when is_qualified_order = 1
                then '1_合格订单（准时且>=4星）'
            when is_delivered = 1 and is_late_delivery = 0
                then '2_准时但低分（<=3星或无评）'
            when is_delivered = 1 and is_late_delivery = 1
                then '3_逾期送达（延迟履约）'
            else '4_未完成履约（取消/在途/缺时间戳）'
        end                                          -- 按互斥分层分组统计
)
select
    order_bucket,                                    -- 订单质量分层名称
    order_cnt,                                       -- 订单数量
    round(order_cnt * 100.0 / sum(order_cnt) over (), 2) as order_share_pct, -- 订单数量占比（%）
    gmv_brl,                                         -- 商品销售金额（雷亚尔）
    round(gmv_brl * 100.0 / nullif(sum(gmv_brl) over (), 0), 2) as gmv_share_pct, -- GMV 占比（%）
    avg_review_score                                 -- 平均客户评分
from bucket_summary
order by order_bucket;                               -- 按分层编号顺序展示


/* 三、查询 2：20 个完整运营月度总 GMV、合格 GMV 与环比增速（2017-01 至 2018-08） */
with monthly_kpi as (
    select
        order_year_month,                            -- 下单年月（YYYY-MM）
        count(*)                                     as orders,       -- 当月总订单数
        round(sum(item_gmv), 2)                      as total_gmv,    -- 当月纯商品销售总额
        round(sum(qualified_gmv), 2)                 as qualified_gmv,-- 当月北极星合格 GMV
        round(sum(qualified_gmv) * 100.0 / nullif(sum(item_gmv), 0), 2) as qualified_gmv_rate_pct, -- 合格 GMV 占比（%）
        round(sum(item_gmv) / nullif(sum(case when item_count > 0 then 1 else 0 end), 0), 2) as aov, -- 含商品订单平均客单价
        round(sum(is_late_delivery) * 100.0 / nullif(sum(is_delivered), 0), 2) as late_rate_pct, -- 签收订单逾期率（%）
        round(avg(review_score), 2)                  as avg_score     -- 当月平均客户评分
    from vw_orders_master
    where order_year_month between '2017-01' and '2018-08' -- 筛选数据完整、非首尾残缺的 20 个运营月
    group by order_year_month                        -- 按月汇总核心经营指标
)
select
    order_year_month,                                -- 统计月份
    orders,                                          -- 订单量
    total_gmv,                                       -- 总商品销售额
    qualified_gmv,                                   -- 合格销售额
    qualified_gmv_rate_pct,                          -- 合格率（%）
    aov,                                             -- 客单价
    late_rate_pct,                                   -- 延迟履约率（%）
    avg_score,                                       -- 平均评分
    round(
        (total_gmv - lag(total_gmv) over (order by order_year_month))
        * 100.0 / nullif(lag(total_gmv) over (order by order_year_month), 0),
        2
    )                                                as gmv_mom_pct   -- 总 GMV 环比增速（%）
from monthly_kpi
order by order_year_month;                           -- 按时间升序排列


/* 四、查询 3：支付方式分布、分期深度与合格率表现 */
with payment_summary as (
    select
        coalesce(primary_payment_type, 'unknown')    as payment_type, -- 主要支付方式分类
        count(*)                                     as orders,       -- 订单数量
        round(sum(payment_total), 2)                 as total_payment,-- 实付总金额（含运费）
        round(avg(nullif(payment_total, 0)), 2)      as aov,          -- 平均实付客单价
        round(avg(nullif(max_installments, 0)), 2)   as avg_installments, -- 平均分期付款期数
        round(sum(is_qualified_order) * 100.0 / count(*), 2) as qualified_rate_pct -- 订单合格率（%）
    from vw_orders_master
    group by coalesce(primary_payment_type, 'unknown') -- 按主要支付方式分组
)
select
    payment_type,                                    -- 支付方式名称
    orders,                                          -- 订单笔数
    round(orders * 100.0 / sum(orders) over (), 2)   as order_share_pct, -- 订单占比（%）
    total_payment,                                   -- 实付总额
    aov,                                             -- 平均实付金额
    avg_installments,                                -- 平均分期期数
    qualified_rate_pct                               -- 合格订单比例（%）
from payment_summary
order by total_payment desc;                         -- 按实付总额降序排列


/* 五、查询 4：Top 15 商品类目盈利规模与合格率排行（按商品明细行防多件放大） */
select
    p.category_en,                                   -- 标准化英文商品类目
    count(distinct oi.order_id)                      as order_cnt,    -- 涉及订单笔数（去重）
    count(*)                                         as item_cnt,     -- 售出商品总件数
    round(sum(oi.price), 2)                          as category_gmv, -- 类目纯商品销售总额
    round(
        sum(case when m.is_qualified_order = 1 then oi.price else 0 end),
        2
    )                                                as qualified_gmv,-- 类目合格 GMV
    round(
        sum(case when m.is_qualified_order = 1 then oi.price else 0 end)
        * 100.0 / nullif(sum(oi.price), 0),
        2
    )                                                as qualified_gmv_rate_pct, -- 类目合格 GMV 占比（%）
    round(
        count(distinct case when m.is_late_delivery = 1 then oi.order_id end)
        * 100.0 / nullif(count(distinct case when m.is_delivered = 1 then oi.order_id end), 0),
        2
    )                                                as late_order_rate_pct, -- 类目签收订单延迟率（%）
    round(avg(m.review_score), 2)                    as avg_review_score -- 类目商品平均评分
from olist_order_items oi
inner join vw_orders_master m
    on oi.order_id = m.order_id                      -- 关联订单主宽表获取履约与评价标签
inner join vw_products_cleaned p
    on oi.product_id = p.product_id                  -- 关联清洗后商品表取得英文类目
group by p.category_en                               -- 按英文类目聚合统计
order by category_gmv desc                           -- 按类目商品销售额降序排列
limit 15;                                            -- 截取规模前 15 大核心类目
