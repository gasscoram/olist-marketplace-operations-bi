/*
 * 项目名称：Olist 多表电商全链路经营诊断、履约归因与口碑监控看板
 * 脚本名称：sql/09_rfm_freight_payment_economics.sql
 * 脚本用途：按自然人构建 RFM 客户价值分层、拆解信用卡分期与支付结构，并量化运费比对口碑评分的冲击
 * 执行顺序：第 9 步（在 sql/03_data_quality_audit.sql 之后执行；纯只读可重复运行）
 */


/* 一、数据库与字符集配置 */
use olist_ecommerce;                                     -- 切换当前工作数据库
set names utf8mb4;                                       -- 统一会话通信字符集为 utf8mb4


/* 二、查询 1：真实自然人 RFM 客户价值分层（按 customer_unique_id 归并） */
with max_ref_date as (                                   -- 获取全站最新订单基准日期
    select max(order_date) as snapshot_date
    from vw_orders_master
    where order_status <> 'canceled'
),
user_rfm_base as (                                       -- 聚合每位自然人的最近购买间隔、下单频次与消费总额
    select
        m.customer_unique_id,                            -- 自然人唯一编号
        datediff((select snapshot_date from max_ref_date), max(m.order_date)) as recency_days, -- 最近消费间隔天数
        count(*) as frequency_orders,                    -- 累计购买订单数
        round(sum(m.item_gmv), 2) as monetary_brl        -- 累计纯商品消费额（雷亚尔）
    from vw_orders_master m
    where m.order_status <> 'canceled'
    group by m.customer_unique_id
),
user_rfm_segment as (                                    -- 按业务规则划分为五大客户价值客群
    select
        *,
        case
            when frequency_orders >= 2 and recency_days <= 180 and monetary_brl >= 200
                then '1_核心高价值复购'
            when frequency_orders >= 2
                then '2_一般复购客户'
            when recency_days <= 180 and monetary_brl >= 150
                then '3_近期高消费新客'
            when recency_days > 180 and monetary_brl >= 150
                then '4_沉睡高客单客户'
            else '5_单次低客单长尾'
        end as rfm_segment                               -- RFM 客户分群标签
    from user_rfm_base
)
select
    rfm_segment,                                         -- 客户价值分层
    count(*) as user_cnt,                                -- 自然人客户数
    round(count(*) * 100.0 / sum(count(*)) over (), 2) as user_share_pct, -- 客户占比（%）
    round(sum(monetary_brl), 2) as total_gmv_brl,        -- 分层累计纯商品 GMV
    round(sum(monetary_brl) * 100.0 / nullif(sum(sum(monetary_brl)) over (), 0), 2) as gmv_share_pct, -- GMV 贡献占比（%）
    round(avg(recency_days), 1) as avg_recency_days,     -- 平均最近消费间隔（天）
    round(avg(monetary_brl), 2) as avg_monetary_brl      -- 人均消费贡献（雷亚尔）
from user_rfm_segment
group by rfm_segment
order by rfm_segment;


/* 三、查询 2：支付方式与信用卡分期档位客单价分布（按订单主表去重） */
with pay_tiers as (
    select
        m.order_id,                                      -- 订单唯一编号
        m.item_gmv,                                      -- 纯商品金额
        m.payment_total,                                 -- 实付总额
        case
            when m.primary_payment_type = 'credit_card' and m.max_installments <= 1
                then '1_信用卡1期(一次性)'
            when m.primary_payment_type = 'credit_card' and m.max_installments between 2 and 3
                then '2_信用卡2至3期'
            when m.primary_payment_type = 'credit_card' and m.max_installments between 4 and 6
                then '3_信用卡4至6期'
            when m.primary_payment_type = 'credit_card' and m.max_installments between 7 and 10
                then '4_信用卡7至10期'
            when m.primary_payment_type = 'credit_card' and m.max_installments > 10
                then '5_信用卡10期以上'
            when m.primary_payment_type = 'boleto'
                then '6_Boleto银行凭证'
            else '7_代金券/借记卡/其他'
        end as payment_installment_tier                  -- 支付方式与分期档位
    from vw_orders_master m
    where m.item_gmv > 0
)
select
    payment_installment_tier,                            -- 支付与分期层级
    count(*) as order_cnt,                               -- 订单数
    round(count(*) * 100.0 / sum(count(*)) over (), 2) as order_share_pct, -- 订单占比（%）
    round(sum(item_gmv), 2) as total_gmv_brl,            -- 商品销售额
    round(avg(item_gmv), 2) as avg_order_gmv_brl,        -- 客单价 AOV（雷亚尔）
    round(avg(payment_total), 2) as avg_payment_brl      -- 含运费实付均值（雷亚尔）
from pay_tiers
group by payment_installment_tier
order by payment_installment_tier;


/* 四、查询 3：运费占商品价格比（Freight-to-Price Ratio）对差评率的影响 */
with freight_buckets as (
    select
        m.order_id,                                      -- 订单编号
        m.review_score,                                  -- 客户评分
        case
            when m.freight_total / m.item_gmv < 0.10 then '1_低运费比 (<10%)'
            when m.freight_total / m.item_gmv < 0.20 then '2_适中运费比 (10%~20%)'
            when m.freight_total / m.item_gmv < 0.35 then '3_偏高运费比 (20%~35%)'
            when m.freight_total / m.item_gmv < 0.50 then '4_高运费比 (35%~50%)'
            else '5_极高运费负担 (>=50%)'
        end as freight_ratio_bucket                      -- 运费占商品金额比例区间
    from vw_orders_master m
    where m.is_delivered = 1                             -- 仅统计完成签收订单
      and m.review_score is not null                     -- 且已提交评分订单
      and m.item_gmv > 0
)
select
    freight_ratio_bucket,                                -- 运费比区间
    count(*) as delivered_reviewed_orders,               -- 已签收已评订单数
    round(count(*) * 100.0 / sum(count(*)) over (), 2) as order_share_pct, -- 订单占比（%）
    round(avg(review_score), 2) as avg_review_score,     -- 平均客户评分
    round(
        sum(case when review_score <= 2 then 1 else 0 end) * 100.0 / count(*),
        2
    ) as bad_review_1_2_pct                              -- 1 至 2 星差评率（%）
from freight_buckets
group by freight_ratio_bucket
order by freight_ratio_bucket;
