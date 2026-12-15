/*
 * 项目名称：多表电商全链路经营诊断、履约归因与口碑监控看板
 * 脚本名称：sql/05_delivery_sla_attribution.sql
 * 脚本用途：量化配送延迟对客户评分的悬崖冲击、拆解各履约阶段耗时、区分商家与承运商责任，并评估跨州履约成本
 * 执行顺序：第 5 步（在 sql/03_data_quality_audit.sql 之后执行；支持重复运行）
 */


/* 一、数据库与字符集配置 */
use olist_ecommerce;                                     -- 切换当前工作数据库
set names utf8mb4;                                       -- 统一会话通信字符集为 utf8mb4


/* 二、查询 1：配送延迟天数梯度对评分与差评率的冲击（时效悬崖分析） */
with sla_buckets as (
    select
        case
            when delay_days < -7
                then '1_提前超7天'
            when delay_days between -7 and -1
                then '2_提前1至7天'
            when delay_days = 0
                then '3_当天准时'
            when delay_days between 1 and 3
                then '4_延迟1至3天'
            when delay_days between 4 and 7
                then '5_延迟4至7天'
            when delay_days between 8 and 14
                then '6_延迟8至14天'
            else '7_延迟15天以上'
        end                                          as delay_bucket,  -- 履约提前/逾期时间段
        count(*)                                     as order_cnt,     -- 该区间签收订单数
        round(avg(review_score), 2)                  as avg_review_score, -- 平均客户评分（1 至 5 星）
        round(
            sum(case when review_score <= 2 then 1 else 0 end) * 100.0 / count(*),
            2
        )                                            as bad_review_1_2_pct, -- 1 至 2 星严重差评率（%）
        round(
            sum(case when review_score = 5 then 1 else 0 end) * 100.0 / count(*),
            2
        )                                            as five_star_rate_pct -- 五星好评率（%）
    from vw_orders_master
    where is_delivered = 1                           -- 仅统计实际完成签收订单
      and review_score is not null                   -- 剔除未评分订单
    group by
        case
            when delay_days < -7
                then '1_提前超7天'
            when delay_days between -7 and -1
                then '2_提前1至7天'
            when delay_days = 0
                then '3_当天准时'
            when delay_days between 1 and 3
                then '4_延迟1至3天'
            when delay_days between 4 and 7
                then '5_延迟4至7天'
            when delay_days between 8 and 14
                then '6_延迟8至14天'
            else '7_延迟15天以上'
        end                                          -- 按延迟梯度汇总评分表现
)
select
    delay_bucket,                                    -- 配送时效区间
    order_cnt,                                       -- 订单数
    round(order_cnt * 100.0 / sum(order_cnt) over (), 2) as order_share_pct, -- 订单占比（%）
    avg_review_score,                                -- 平均评分
    bad_review_1_2_pct,                              -- 低分差评率（%）
    five_star_rate_pct                               -- 五星好评率（%）
from sla_buckets
order by delay_bucket;                               -- 按提前到重度逾期顺序展示


/* 三、查询 2：准时订单与逾期订单分阶段履约耗时对比 */
select
    case
        when m.is_late_delivery = 1 then '2_逾期送达'
        else '1_准时送达'
    end                                              as delivery_status, -- 准时或逾期状态
    count(*)                                         as order_cnt,       -- 有效时间戳订单数
    round(
        avg(timestampdiff(second, m.order_purchase_timestamp, m.order_approved_at) / 3600.0),
        2
    )                                                as avg_approval_hours, -- 付款审核平均耗时（小时）
    round(
        avg(timestampdiff(second, m.order_approved_at, m.order_delivered_carrier_date) / 86400.0),
        2
    )                                                as avg_seller_handover_days, -- 商家备货交运平均耗时（天）
    round(
        avg(timestampdiff(second, m.order_delivered_carrier_date, m.order_delivered_customer_date) / 86400.0),
        2
    )                                                as avg_carrier_transit_days, -- 承运商干线运输平均耗时（天）
    round(
        avg(timestampdiff(second, m.order_purchase_timestamp, m.order_delivered_customer_date) / 86400.0),
        2
    )                                                as avg_total_delivery_days, -- 下单至签收全流程耗时（天）
    round(
        sum(case when m.order_delivered_carrier_date > i.max_shipping_limit_date then 1 else 0 end)
        * 100.0 / count(*),
        2
    )                                                as seller_ship_overdue_pct, -- 商家超时发货占比（%）
    round(avg(m.review_score), 2)                    as avg_review_score -- 平均客户评分
from vw_orders_master m
inner join vw_order_items_agg i
    on m.order_id = i.order_id                       -- 关联商品汇总表取得最晚发货期限
where m.is_delivered = 1                             -- 仅统计完成签收订单
  and m.order_approved_at is not null
  and m.order_delivered_carrier_date is not null
  and m.order_approved_at >= m.order_purchase_timestamp           -- 过滤付款审核时间倒挂记录
  and m.order_delivered_carrier_date >= m.order_approved_at       -- 过滤揽收时间倒挂记录
  and m.order_delivered_customer_date >= m.order_delivered_carrier_date -- 过滤签收时间倒挂记录
group by
    case
        when m.is_late_delivery = 1 then '2_逾期送达'
        else '1_准时送达'
    end                                              -- 按是否逾期分组对比耗时
order by delivery_status;


/* 四、查询 3：逾期送达订单责任归属（商家延迟交运 vs 承运商干线慢） */
with late_attribution as (
    select
        case
            when m.order_delivered_carrier_date <= i.max_shipping_limit_date
                then '1_仅承运商干线延迟（商家按时交运）'
            else '2_商家超时交运导致逾期'
        end                                          as late_root_cause, -- 逾期核心责任归因
        count(*)                                     as late_order_cnt,  -- 该类逾期订单数
        round(avg(m.delay_days), 2)                  as avg_delay_days,  -- 平均逾期天数
        round(avg(m.review_score), 2)                as avg_review_score -- 平均评分
    from vw_orders_master m
    inner join vw_order_items_agg i
        on m.order_id = i.order_id                   -- 关联取得卖家最晚发货时限
    where m.is_delivered = 1                         -- 已完成签收
      and m.is_late_delivery = 1                     -- 实际送达晚于承诺预计时间
      and m.order_delivered_carrier_date is not null
      and i.max_shipping_limit_date is not null
    group by
        case
            when m.order_delivered_carrier_date <= i.max_shipping_limit_date
                then '1_仅承运商干线延迟（商家按时交运）'
            else '2_商家超时交运导致逾期'
        end                                          -- 按交运是否超时分组统计
)
select
    late_root_cause,                                 -- 逾期根因类别
    late_order_cnt,                                  -- 逾期订单数
    round(late_order_cnt * 100.0 / sum(late_order_cnt) over (), 2) as share_pct, -- 占全部逾期单比例（%）
    avg_delay_days,                                  -- 平均逾期天数
    avg_review_score                                 -- 平均评分
from late_attribution
order by late_order_cnt desc;                        -- 按责任占比降序排列


/* 五、查询 4a：巴西重点州属物流履约、运费与评分表现（签收单 >= 500 州属） */
select
    m.customer_state,                                -- 收货客户所在州代码
    count(*)                                         as delivered_orders, -- 已签收订单数
    round(
        sum(case when m.customer_state <> s.seller_state then 1 else 0 end) * 100.0 / count(*),
        2
    )                                                as cross_state_rate_pct, -- 跨州发货订单占比（%）
    round(avg(m.actual_delivery_days), 2)            as avg_delivery_days,    -- 平均配送总天数
    round(sum(m.is_late_delivery) * 100.0 / count(*), 2) as late_rate_pct,    -- 州内订单逾期率（%）
    round(avg(m.freight_total), 2)                   as avg_freight_brl,      -- 单均运费（雷亚尔）
    round(avg(m.review_score), 2)                    as avg_review_score,     -- 平均客户评分
    round(
        sum(case when m.review_score <= 2 then 1 else 0 end) * 100.0
        / nullif(count(m.review_score), 0),
        2
    )                                                as bad_review_1_2_pct    -- 低分差评率（%）
from vw_orders_master m
inner join olist_sellers s
    on m.primary_seller_id = s.seller_id             -- 关联主卖家所在州属
where m.is_delivered = 1                             -- 仅统计完成签收订单
group by m.customer_state                            -- 按客户所在州分组
having count(*) >= 500                               -- 过滤样本量不足 500 单的小州
order by late_rate_pct desc;                         -- 按逾期率从高到低排列，突出物流薄弱州


/* 六、查询 4b：同州履约与跨州履约效率及口碑对比 */
with route_scope as (
    select
        case
            when m.customer_state = s.seller_state then '1_同州履约'
            else '2_跨州履约'
        end                                          as delivery_route,   -- 同州或跨州履约路径
        count(*)                                     as delivered_orders, -- 签收订单数
        round(avg(m.actual_delivery_days), 2)        as avg_delivery_days,-- 平均配送耗时（天）
        round(sum(m.is_late_delivery) * 100.0 / count(*), 2) as late_rate_pct, -- 逾期率（%）
        round(avg(m.freight_total), 2)               as avg_freight_brl,  -- 单均运费（雷亚尔）
        round(avg(m.review_score), 2)                as avg_review_score, -- 平均客户评分
        round(
            sum(case when m.review_score <= 2 then 1 else 0 end) * 100.0
            / nullif(count(m.review_score), 0),
            2
        )                                            as bad_review_1_2_pct -- 低分差评率（%）
    from vw_orders_master m
    inner join olist_sellers s
        on m.primary_seller_id = s.seller_id         -- 关联取得卖家所在州属
    where m.is_delivered = 1                         -- 仅统计已完成签收订单
      and m.customer_state is not null
      and s.seller_state is not null
    group by
        case
            when m.customer_state = s.seller_state then '1_同州履约'
            else '2_跨州履约'
        end                                          -- 按同州/跨州路线汇总
)
select
    delivery_route,                                  -- 配送路线类别
    delivered_orders,                                -- 订单数
    round(delivered_orders * 100.0 / sum(delivered_orders) over (), 2) as order_share_pct, -- 订单占比（%）
    avg_delivery_days,                               -- 平均耗时（天）
    late_rate_pct,                                   -- 逾期率（%）
    avg_freight_brl,                                 -- 单均运费（雷亚尔）
    avg_review_score,                                -- 平均评分
    bad_review_1_2_pct                               -- 低分差评率（%）
from route_scope
order by delivery_route;
