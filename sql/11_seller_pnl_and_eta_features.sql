/*
 * 项目名称：Olist 多表电商全链路经营诊断、履约归因与口碑监控看板
 * 脚本名称：sql/11_seller_pnl_and_eta_features.sql
 * 脚本用途：核算 3,056 家非取消单活跃卖家的平台 P&L 边际净贡献（10% 佣金 + 80 R$/月费 - 差评声誉损耗），
 *           并提取无信息泄露的下单时刻特征表，用于分位数回归动态 ETA 承诺期建模
 * 执行顺序：第 11 步（在 sql/03_data_quality_audit.sql 之后执行；纯只读可重复运行）
 */

/* 一、数据库与字符集配置 */
use olist_ecommerce;                                     -- 切换当前工作数据库
set names utf8mb4;                                       -- 统一会话通信字符集为 utf8mb4


/* 二、查询 1：卖家平台 P&L 损益仿真（佣金 + 月度订阅 - 差评声誉与客诉处理成本） */
with review_cost_by_order as (                           -- 按订单评分核算客诉与声誉补偿成本（1星=100, 2星=50, 3星=40 R$）
    select
        r.order_id,
        avg(r.review_score) as avg_review_score,
        case
            when avg(r.review_score) <= 1.5 then 100.0
            when avg(r.review_score) <= 2.5 then 50.0
            when avg(r.review_score) <= 3.5 then 40.0
            else 0.0
        end as order_rep_cost_brl
    from vw_order_reviews_latest r
    group by r.order_id
),
item_cnt_per_order as (                                  -- 统计每单商品件数，用于均摊跨卖家多件订单的声誉成本
    select
        order_id,
        count(*) as item_cnt
    from olist_order_items
    group by order_id
),
seller_pnl_base as (                                     -- 汇总每位卖家活跃月份、成交 GMV 与分摊差评损耗
    select
        oi.seller_id,
        count(distinct oi.order_id) as orders,
        round(sum(oi.price), 2) as gmv_brl,
        greatest(
            1,
            ceil(datediff(max(o.order_purchase_timestamp), min(o.order_purchase_timestamp)) / 30.0)
        ) as months_active,
        round(sum(coalesce(rc.order_rep_cost_brl, 0) / ic.item_cnt), 2) as reputation_cost_brl,
        round(avg(rc.avg_review_score), 2) as avg_review_score
    from olist_order_items oi
    inner join olist_orders o
        on oi.order_id = o.order_id
    inner join item_cnt_per_order ic
        on oi.order_id = ic.order_id
    left join review_cost_by_order rc
        on oi.order_id = rc.order_id
    where o.order_status <> 'canceled'
    group by oi.seller_id
)
select
    seller_id,                                           -- 卖家唯一编号
    orders,                                              -- 累计订单数
    gmv_brl,                                             -- 累计纯商品 GMV（雷亚尔）
    months_active,                                       -- 活跃月数
    round(gmv_brl * 0.10, 2) as commission_rev_brl,      -- 10% 平台交易佣金收入
    round(months_active * 80.0, 2) as sub_rev_brl,       -- 80 R$/月平台服务订阅费
    reputation_cost_brl,                                 -- 分摊差评客诉成本
    round(gmv_brl * 0.10 + months_active * 80.0 - reputation_cost_brl, 2) as net_profit_brl, -- 卖家净贡献利润
    avg_review_score                                     -- 平均评分
from seller_pnl_base
order by net_profit_brl asc
limit 30;


/* 三、查询 2：下单时刻动态 ETA 承诺期建模特征宽表提取（无未来信息泄露） */
select
    o.order_id,                                          -- 订单唯一编号
    o.order_purchase_timestamp,                          -- 下单时间戳
    min(s.seller_state) as seller_state,                 -- 发货卖家所在州（多卖家取首个保持订单粒度）
    c.customer_state,                                    -- 收货买家所在州
    case when min(s.seller_state) <> c.customer_state then 1 else 0 end as is_interstate, -- 是否跨州履约
    count(oi.order_item_id) as item_cnt,                 -- 商品总件数
    round(sum(oi.freight_value), 2) as freight_total_brl, -- 订单总运费
    round(sum(coalesce(p.product_weight_g, 500)) / 1000.0, 3) as total_weight_kg, -- 商品总重量（千克）
    round(timestampdiff(hour, o.order_purchase_timestamp, o.order_delivered_customer_date) / 24.0, 2) as actual_days, -- 实际交付天数
    round(timestampdiff(hour, o.order_purchase_timestamp, o.order_estimated_delivery_date) / 24.0, 2) as olist_eta_days -- 官方承诺天数
from olist_orders o
inner join olist_order_items oi
    on o.order_id = oi.order_id
inner join olist_sellers s
    on oi.seller_id = s.seller_id
inner join olist_customers c
    on o.customer_id = c.customer_id
left join olist_products p
    on oi.product_id = p.product_id
where o.order_status = 'delivered'
  and o.order_delivered_customer_date is not null
  and o.order_estimated_delivery_date is not null
group by
    o.order_id,
    o.order_purchase_timestamp,
    o.order_delivered_customer_date,
    o.order_estimated_delivery_date,
    c.customer_state
having actual_days > 0 and actual_days <= 90;
