/*
 * 项目名称：多表电商全链路经营诊断、履约归因与口碑监控看板
 * 脚本名称：sql/03_data_quality_audit.sql
 * 脚本用途：排查 8 类生产级脏数据问题，并构建 5 张防重复放大的基础清洗视图
 * 执行顺序：第 3 步（在 sql/02_load_data.sql 之后执行；支持重复运行）
 */


/* 一、数据库与字符集配置 */
use olist_ecommerce;                                     -- 切换当前工作数据库
set names utf8mb4;                                       -- 统一会话通信字符集为 utf8mb4


/* 二、全库 8 项生产级数据质量体检 */
select
    '1. 存在跨单复购的自然人客户数'                 as check_item,
    count(*)                                         as issue_rows,
    '同一自然人对应多个 customer_id，复购必须按 customer_unique_id 归并' as business_rule
from (
    select
        customer_unique_id                           -- 按真实自然人标识分组
    from olist_customers
    group by customer_unique_id
    having count(*) > 1                              -- 筛选下单超过 1 次的客户
) as t_repeat_cust
union all
select
    '2. 状态为已签收但送达时间为空的订单',
    count(*),
    '剔除缺失送达时间戳的异常签收记录后再计算履约时效'
from olist_orders
where order_status = 'delivered'                     -- 状态标记为已签收
  and order_delivered_customer_date is null          -- 但实际送达时间缺失
union all
select
    '3. 承运商揽收时间早于下单时间的订单',
    count(*),
    '存在系统时钟偏差记录，计算各阶段耗时须做非负保护'
from olist_orders
where order_delivered_carrier_date is not null       -- 已存在承运商揽收时间
  and order_delivered_carrier_date < order_purchase_timestamp -- 早于客户下单时间
union all
select
    '4. 客户签收时间早于揽收时间的订单',
    count(*),
    '干线物流时间戳倒挂记录，统计配送耗时时应置空剔除'
from olist_orders
where order_delivered_customer_date is not null      -- 已存在客户签收时间
  and order_delivered_carrier_date is not null       -- 已存在承运商揽收时间
  and order_delivered_customer_date < order_delivered_carrier_date -- 签收早于揽收
union all
select
    '5. 拆分多笔支付流水的订单数',
    count(*),
    '单笔订单可组合多张卡或代金券付款，直接连表会导致商品金额倍增'
from (
    select
        order_id                                     -- 按订单编号汇总支付流水
    from olist_order_payments
    group by order_id
    having count(*) > 1                              -- 筛选存在多条支付记录的订单
) as t_multi_pay
union all
select
    '6. 缺少商品明细记录的订单数',
    count(*),
    '主要为取消或无货订单，核算商品级 GMV 时须左连接明细表'
from olist_orders o
left join olist_order_items i
    on o.order_id = i.order_id                       -- 左连接商品明细表
where i.order_id is null                             -- 筛选无商品明细的订单
union all
select
    '7. 拥有多条评价记录的订单数',
    count(*),
    '同一订单可能出现多条评价，须按最新评价时间去重至一单一行'
from (
    select
        order_id                                     -- 按订单编号汇总评价数量
    from olist_order_reviews
    group by order_id
    having count(*) > 1                              -- 筛选评价条数超过 1 条的订单
) as t_multi_rev
union all
select
    '8. 缺失类目或缺少英文映射的商品数',
    count(*),
    '含 610 件空类目及 2 个未收录葡语类目，需补充映射防类目丢失'
from olist_products p
left join product_category_translation t
    on p.product_category_name = t.product_category_name -- 关联官方类目翻译表
where p.product_category_name is null                -- 类目字段为空
   or t.product_category_name is null;               -- 或未在翻译表中匹配到


/* 三、构建 5 张防连表放大标准清洗视图 */

/* 视图 1：商品清洗视图（补齐空类目与缺失的两个官方类目名称） */
create or replace view vw_products_cleaned as
select
    p.product_id,                                    -- 商品唯一编号
    coalesce(p.product_category_name, 'unknown')     as category_pt, -- 原始葡语类目名（空值补为 unknown）
    case
        when p.product_category_name = 'pc_gamer'
            then 'pc_gamer'                          -- 补充未翻译类目 1：游戏电脑
        when p.product_category_name = 'portateis_cozinha_e_preparadores_de_alimentos'
            then 'portable_kitchen_food_preparers'   -- 补充未翻译类目 2：便携厨房食品加工机
        else coalesce(t.product_category_name_english, 'unknown') -- 默认取官方英文名，空值补为 unknown
    end                                              as category_en, -- 标准化英文类目名
    p.product_name_lenght,                           -- 商品标题字符长度
    p.product_description_lenght,                    -- 商品详情描述长度
    p.product_photos_qty,                            -- 商品展示图片数量
    p.product_weight_g,                              -- 商品重量（克）
    p.product_length_cm,                             -- 商品长度（厘米）
    p.product_height_cm,                             -- 商品高度（厘米）
    p.product_width_cm                               -- 商品宽度（厘米）
from olist_products p
left join product_category_translation t
    on p.product_category_name = t.product_category_name; -- 按葡语类目左连接翻译表

/* 视图 2：订单商品明细汇总视图（严格压缩至一单一行的订单粒度） */
create or replace view vw_order_items_agg as
select
    oi.order_id,                                     -- 订单唯一编号
    count(*)                                         as item_count,   -- 订单内包含商品总件数
    count(distinct oi.seller_id)                     as seller_count, -- 涉及卖家数量
    min(oi.seller_id)                                as primary_seller_id,  -- 主归因卖家编号
    min(oi.product_id)                               as primary_product_id, -- 主归因商品编号
    round(sum(oi.price), 2)                          as item_gmv,     -- 纯商品销售总额（不含运费）
    round(sum(oi.freight_value), 2)                  as freight_total,-- 订单运费总额
    round(sum(oi.price + oi.freight_value), 2)       as order_gross_amount, -- 含运费订单总额
    max(oi.shipping_limit_date)                      as max_shipping_limit_date -- 最晚发货期限
from olist_order_items oi
group by oi.order_id;                                -- 按订单编号聚合防明细膨胀

/* 视图 3：订单支付流水汇总视图（消除一单多付引起的金额重复问题） */
create or replace view vw_order_payments_agg as
select
    op.order_id,                                     -- 订单唯一编号
    count(*)                                         as payment_rows, -- 拆分支付流水笔数
    round(sum(op.payment_value), 2)                  as payment_total,-- 订单实付总金额（美元/雷亚尔）
    max(op.payment_installments)                     as max_installments, -- 最高分期付款期数
    coalesce(
        max(case when op.payment_sequential = 1 then op.payment_type end),
        min(op.payment_type)
    )                                                as primary_payment_type -- 首笔主要支付方式
from olist_order_payments op
group by op.order_id;                                -- 按订单编号聚合至唯一主行

/* 视图 4：订单最新评价视图（一单仅保留最新一条有效评价记录） */
create or replace view vw_order_reviews_latest as
with ranked_reviews as (
    select
        r.review_id,                                 -- 评价唯一编号
        r.order_id,                                  -- 关联订单编号
        r.review_score,                              -- 客户评分（1 至 5 星）
        r.review_comment_title,                      -- 客户评价标题
        r.review_comment_message,                    -- 客户评价正文
        case
            when coalesce(trim(r.review_comment_title), '') <> ''
              or coalesce(trim(r.review_comment_message), '') <> ''
            then 1 else 0
        end                                          as has_text_comment, -- 是否包含文字评价标记
        r.review_creation_date,                      -- 评价邀请发送时间
        r.review_answer_timestamp,                   -- 客户提交评价时间
        row_number() over (
            partition by r.order_id
            order by r.review_answer_timestamp desc, r.review_id desc
        )                                            as rn            -- 同订单按最新提交时间排序
    from olist_order_reviews r
)
select
    review_id,                                       -- 最新评价编号
    order_id,                                        -- 订单唯一编号
    review_score,                                    -- 最终保留评分
    review_comment_title,                            -- 评价标题
    review_comment_message,                          -- 评价正文
    has_text_comment,                                -- 是否有文字评论（1=有，0=仅打星）
    review_creation_date,                            -- 评价邀请时间
    review_answer_timestamp                          -- 评价提交时间
from ranked_reviews
where rn = 1;                                        -- 仅保留每笔订单最新一条记录

/* 视图 5：订单主宽表视图（整合订单、自然人客户、金额、评价及北极星合格口径） */
create or replace view vw_orders_master as
select
    o.order_id,                                      -- 订单唯一编号
    o.customer_id,                                   -- 订单级客户编号
    c.customer_unique_id,                            -- 真实自然人唯一标识
    c.customer_city,                                 -- 客户城市
    c.customer_state,                                -- 客户州属代码
    o.order_status,                                  -- 订单当前状态
    date(o.order_purchase_timestamp)                 as order_date,   -- 下单日期
    date_format(o.order_purchase_timestamp, '%Y-%m') as order_year_month, -- 下单年月
    o.order_purchase_timestamp,                      -- 下单完整时间戳
    o.order_approved_at,                             -- 付款审核通过时间
    o.order_delivered_carrier_date,                  -- 承运商揽收时间
    o.order_delivered_customer_date,                 -- 客户实际签收时间
    o.order_estimated_delivery_date,                 -- 承诺预计送达时间
    coalesce(i.item_count, 0)                        as item_count,   -- 商品件数
    coalesce(i.seller_count, 0)                      as seller_count, -- 涉及卖家数
    i.primary_seller_id,                             -- 主归因卖家编号
    i.primary_product_id,                            -- 主归因商品编号
    coalesce(i.item_gmv, 0.00)                       as item_gmv,     -- 纯商品销售金额
    coalesce(i.freight_total, 0.00)                  as freight_total,-- 运费总额
    coalesce(i.order_gross_amount, 0.00)             as order_gross_amount, -- 含运费订单总额
    coalesce(p.payment_total, 0.00)                  as payment_total,-- 实付总金额
    p.primary_payment_type,                          -- 主要支付方式
    coalesce(p.max_installments, 0)                  as max_installments, -- 分期期数
    r.review_id,                                     -- 最新评价编号
    r.review_score,                                  -- 订单评分（1 至 5 星）
    coalesce(r.has_text_comment, 0)                  as has_text_comment, -- 是否有文字评论
    case
        when o.order_status = 'delivered'
         and o.order_delivered_customer_date is not null
        then 1 else 0
    end                                              as is_delivered, -- 是否完成签收标记
    case
        when o.order_status = 'delivered'
         and o.order_delivered_customer_date > o.order_estimated_delivery_date
        then 1 else 0
    end                                              as is_late_delivery, -- 是否逾期送达标记
    case
        when o.order_status = 'delivered'
         and o.order_delivered_customer_date is not null
        then datediff(o.order_delivered_customer_date, o.order_estimated_delivery_date)
        else null
    end                                              as delay_days,   -- 延迟天数（正数表示逾期，负数表示提前）
    case
        when o.order_status = 'delivered'
         and o.order_delivered_customer_date is not null
         and o.order_delivered_customer_date >= o.order_purchase_timestamp
        then datediff(o.order_delivered_customer_date, o.order_purchase_timestamp)
        else null
    end                                              as actual_delivery_days, -- 下单至签收总耗时天数
    case
        when o.order_status = 'delivered'
         and o.order_delivered_customer_date is not null
         and o.order_delivered_customer_date <= o.order_estimated_delivery_date
         and coalesce(r.review_score, 0) >= 4
        then 1 else 0
    end                                              as is_qualified_order, -- 北极星合格订单标记（准时签收且 >=4 星）
    case
        when o.order_status = 'delivered'
         and o.order_delivered_customer_date is not null
         and o.order_delivered_customer_date <= o.order_estimated_delivery_date
         and coalesce(r.review_score, 0) >= 4
        then coalesce(i.item_gmv, 0.00)
        else 0.00
    end                                              as qualified_gmv -- 合格商品销售总额（北极星核心指标）
from olist_orders o
inner join olist_customers c
    on o.customer_id = c.customer_id                 -- 关联客户信息取得自然人编号
left join vw_order_items_agg i
    on o.order_id = i.order_id                       -- 左连接商品汇总视图（1 对 0/1）
left join vw_order_payments_agg p
    on o.order_id = p.order_id                       -- 左连接支付汇总视图（1 对 0/1）
left join vw_order_reviews_latest r
    on o.order_id = r.order_id;                      -- 左连接去重评价视图（1 对 0/1）


/* 四、防放大与北极星核心基线核验（确认 total_orders = 99441 无膨胀） */
select
    count(*)                                         as total_orders,     -- 订单总行数（应严格等于 99,441）
    sum(is_delivered)                                as delivered_orders, -- 有效签收订单数
    sum(is_qualified_order)                          as qualified_orders, -- 合格订单数（准时且 >=4 星）
    round(sum(item_gmv), 2)                          as total_item_gmv,   -- 全站纯商品销售总额
    round(sum(qualified_gmv), 2)                     as qualified_gmv,    -- 合格商品销售总额
    round(sum(qualified_gmv) / sum(item_gmv) * 100, 2) as qualified_gmv_rate_pct -- 合格 GMV 占比（%）
from vw_orders_master;
