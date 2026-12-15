/*
 * 项目名称：Olist 多表电商全链路经营诊断、履约归因与口碑监控看板
 * 脚本名称：sql/10_corridor_split_order_and_product_weight.sql
 * 脚本用途：核算同州与跨州履约走廊、跨卖家拆单对差评率的冲击、商品重量分档运费经济性，
 *           以及跨类目关联购买组合（篮子分析）
 * 执行顺序：第 10 步（在 sql/03_data_quality_audit.sql 之后执行；纯只读可重复运行）
 */

/* 一、数据库与字符集配置 */
use olist_ecommerce;                                     -- 切换当前工作数据库
set names utf8mb4;                                       -- 统一会话通信字符集为 utf8mb4


/* 二、查询 1：同州 vs 跨州履约效率对比及重点跨州物流走廊排名 */
with order_corridor_base as (                            -- 按订单聚合履约路径、客单价、运费及评分
    select
        o.order_id,
        o.customer_state,
        min(oi.seller_state) as primary_seller_state,
        case
            when min(oi.seller_state) = o.customer_state then '同州履约'
            else '跨州履约'
        end as delivery_route,
        concat(min(oi.seller_state), '->', o.customer_state) as corridor,
        o.is_late_delivery,
        timestampdiff(hour, o.order_purchase_timestamp, o.order_delivered_customer_date) / 24.0 as actual_days,
        o.item_gmv,
        o.freight_total,
        o.review_score,
        case when o.review_score <= 2 then 1.0 when o.review_score is not null then 0.0 else null end as is_bad_review
    from vw_orders_master o
    inner join (
        select
            oi_raw.order_id,
            s.seller_state
        from olist_order_items oi_raw
        inner join olist_sellers s
            on oi_raw.seller_id = s.seller_id
    ) oi
        on o.order_id = oi.order_id
    where o.order_status = 'delivered'
      and o.order_delivered_customer_date is not null
      and o.order_estimated_delivery_date is not null
    group by
        o.order_id,
        o.customer_state,
        o.is_late_delivery,
        o.order_purchase_timestamp,
        o.order_delivered_customer_date,
        o.item_gmv,
        o.freight_total,
        o.review_score
)
select
    delivery_route,                                      -- 同州或跨州履约标识
    count(*) as delivered_orders,                        -- 已签收订单数
    round(avg(actual_days), 2) as avg_delivery_days,     -- 平均签收天数
    round(avg(is_late_delivery) * 100.0, 2) as late_rate_pct, -- 签收逾期率（%）
    round(avg(freight_total), 2) as avg_freight_brl,     -- 均单运费（雷亚尔）
    round(sum(freight_total) * 100.0 / nullif(sum(item_gmv), 0), 2) as freight_to_gmv_pct, -- 运费占商品金额比（%）
    round(avg(review_score), 2) as avg_review_score,     -- 平均评分
    round(avg(is_bad_review) * 100.0, 2) as bad_review_pct -- 1-2星差评率（%）
from order_corridor_base
group by delivery_route;

with order_corridor_base as (
    select
        o.order_id,
        concat(min(s.seller_state), '->', o.customer_state) as corridor,
        min(s.seller_state) as seller_state,
        o.customer_state,
        o.is_late_delivery,
        timestampdiff(hour, o.order_purchase_timestamp, o.order_delivered_customer_date) / 24.0 as actual_days,
        o.item_gmv,
        o.freight_total,
        case when o.review_score <= 2 then 1.0 when o.review_score is not null then 0.0 else null end as is_bad_review
    from vw_orders_master o
    inner join olist_order_items oi
        on o.order_id = oi.order_id
    inner join olist_sellers s
        on oi.seller_id = s.seller_id
    where o.order_status = 'delivered'
      and o.order_delivered_customer_date is not null
    group by
        o.order_id,
        o.customer_state,
        o.is_late_delivery,
        o.order_purchase_timestamp,
        o.order_delivered_customer_date,
        o.item_gmv,
        o.freight_total,
        o.review_score
)
select
    corridor,                                            -- 发货州 -> 收货州走廊
    seller_state,
    customer_state,
    count(*) as orders,                                  -- 走廊订单数
    round(avg(actual_days), 2) as avg_delivery_days,     -- 平均配送天数
    round(avg(is_late_delivery) * 100.0, 2) as late_rate_pct, -- 签收逾期率（%）
    round(avg(freight_total), 2) as avg_freight_brl,     -- 均单运费（雷亚尔）
    round(avg(is_bad_review) * 100.0, 2) as bad_review_pct, -- 差评率（%）
    round(sum(item_gmv), 2) as gmv_brl                   -- 走廊累计 GMV
from order_corridor_base
group by corridor, seller_state, customer_state
having count(*) >= 600
order by late_rate_pct desc;


/* 三、查询 2：单件订单、多件同卖家订单与跨卖家拆单口碑对比 */
with order_struct_agg as (
    select
        o.order_id,
        count(oi.order_item_id) as item_cnt,
        count(distinct oi.seller_id) as seller_cnt,
        o.item_gmv,
        o.freight_total,
        o.is_late_delivery,
        o.review_score,
        case when o.review_score <= 2 then 1.0 when o.review_score is not null then 0.0 else null end as is_bad_review
    from vw_orders_master o
    inner join olist_order_items oi
        on o.order_id = oi.order_id
    where o.order_status = 'delivered'
      and o.order_delivered_customer_date is not null
    group by o.order_id, o.item_gmv, o.freight_total, o.is_late_delivery, o.review_score
)
select
    case
        when item_cnt = 1 then '单件订单 (1件)'
        when seller_cnt = 1 then '多件同卖家 (≥2件/1卖家)'
        else '跨卖家拆单 (≥2卖家)'
    end as order_structure,                              -- 订单拆包结构类型
    count(*) as orders,                                  -- 订单数
    round(avg(item_cnt), 2) as avg_items,                -- 单均商品件数
    round(avg(item_gmv), 2) as avg_price_brl,            -- 均单商品金额
    round(avg(freight_total), 2) as avg_freight_brl,     -- 均单运费金额
    round(avg(is_late_delivery) * 100.0, 2) as late_rate_pct, -- 签收逾期率（%）
    round(avg(review_score), 2) as avg_review_score,     -- 平均评分
    round(avg(is_bad_review) * 100.0, 2) as bad_review_pct -- 1-2星差评率（%）
from order_struct_agg
group by order_structure
order by bad_review_pct asc;


/* 四、查询 3：商品物理重量分档与运费比、配送时效及差评率对比 */
with item_weight_base as (
    select
        oi.order_item_id,
        oi.order_id,
        oi.price,
        oi.freight_value,
        p.product_weight_g / 1000.0 as weight_kg,
        o.is_late_delivery,
        case when o.review_score <= 2 then 1.0 when o.review_score is not null then 0.0 else null end as is_bad_review,
        timestampdiff(hour, o.order_purchase_timestamp, o.order_delivered_customer_date) / 24.0 as actual_days
    from olist_order_items oi
    inner join olist_products p
        on oi.product_id = p.product_id
    inner join vw_orders_master o
        on oi.order_id = o.order_id
    where o.order_status = 'delivered'
      and o.order_delivered_customer_date is not null
      and p.product_weight_g is not null
)
select
    case
        when weight_kg <= 0.5 then '≤0.5kg 轻小件'
        when weight_kg <= 1.5 then '0.5-1.5kg 标准件'
        when weight_kg <= 5.0 then '1.5-5kg 中重件'
        when weight_kg <= 15.0 then '5-15kg 大件'
        else '>15kg 超重件'
    end as weight_band,                                  -- 商品重量分档
    count(*) as items,                                   -- 商品件数
    round(avg(price), 2) as avg_price_brl,               -- 件均商品单价
    round(avg(freight_value), 2) as avg_freight_brl,     -- 件均运费
    round(sum(freight_value) * 100.0 / nullif(sum(price), 0), 2) as freight_to_price_pct, -- 运费占货值比（%）
    round(avg(actual_days), 2) as avg_delivery_days,     -- 平均签收天数
    round(avg(is_late_delivery) * 100.0, 2) as late_rate_pct, -- 逾期率（%）
    round(avg(is_bad_review) * 100.0, 2) as bad_review_pct -- 差评率（%）
from item_weight_base
group by weight_band
order by avg_freight_brl asc;
