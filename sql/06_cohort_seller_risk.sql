/*
 * 项目名称：多表电商全链路经营诊断、履约归因与口碑监控看板
 * 脚本名称：sql/06_cohort_seller_risk.sql
 * 脚本用途：按真实自然人核算复购频次与同期群月度留存矩阵，拆解卖家集中度与高风险卖家预警清单
 * 执行顺序：第 6 步（在 sql/03_data_quality_audit.sql 之后执行；支持重复运行）
 */


/* 一、数据库与字符集配置 */
use olist_ecommerce;                                     -- 切换当前工作数据库
set names utf8mb4;                                       -- 统一会话通信字符集为 utf8mb4


/* 二、查询 1：真实自然人客户购买频次分层（按 customer_unique_id 归并） */
with user_orders as (
    select
        customer_unique_id,                          -- 真实自然人唯一标识
        count(*)                                     as order_cnt, -- 该客户累计下单数
        round(sum(item_gmv), 2)                      as user_gmv   -- 该客户累计贡献商品销售额
    from vw_orders_master
    group by customer_unique_id                      -- 按自然人归并跨单记录
),
freq_summary as (
    select
        case
            when order_cnt = 1 then '1_单次购买客户'
            when order_cnt = 2 then '2_复购2单客户'
            else '3_复购3单及以上客户'
        end                                          as freq_bucket,  -- 购买频次层级
        count(*)                                     as user_cnt,     -- 该层自然人客户数
        sum(order_cnt)                               as total_orders, -- 该层累计订单数
        round(sum(user_gmv), 2)                      as total_gmv,    -- 该层累计贡献 GMV
        round(avg(user_gmv), 2)                      as avg_ltv_brl   -- 人均累计消费额（雷亚尔）
    from user_orders
    group by
        case
            when order_cnt = 1 then '1_单次购买客户'
            when order_cnt = 2 then '2_复购2单客户'
            else '3_复购3单及以上客户'
        end                                          -- 按购买频次分组汇总
)
select
    freq_bucket,                                     -- 客户购买频次分层
    user_cnt,                                        -- 独立自然人数
    round(user_cnt * 100.0 / sum(user_cnt) over (), 2) as user_share_pct, -- 客户数占比（%）
    total_orders,                                    -- 订单总数
    total_gmv,                                       -- 贡献总销售额
    round(total_gmv * 100.0 / nullif(sum(total_gmv) over (), 0), 2) as gmv_share_pct, -- GMV 占比（%）
    avg_ltv_brl                                      -- 人均累计贡献（雷亚尔）
from freq_summary
order by freq_bucket;                                -- 按频次由低到高排列


/* 三、查询 2：月度新客同期群（Cohort）M1 至 M6 复购留存矩阵（2017-01 至 2018-02） */
with user_first_month as (
    select
        customer_unique_id,                          -- 真实自然人唯一标识
        min(order_year_month)                        as cohort_month -- 首单所在年月
    from vw_orders_master
    where order_year_month between '2017-01' and '2018-08' -- 限定完整运营观察窗
    group by customer_unique_id                      -- 定位每位自然人的首次下单月份
),
cohort_activity as (
    select
        f.cohort_month,                              -- 所属同期群首访月份
        f.customer_unique_id,                        -- 自然人唯一标识
        period_diff(
            cast(date_format(m.order_date, '%Y%m') as unsigned),
            cast(replace(f.cohort_month, '-', '') as unsigned)
        )                                            as month_offset -- 距离首单的间隔月数（M0..M6）
    from user_first_month f
    inner join vw_orders_master m
        on f.customer_unique_id = m.customer_unique_id -- 关联该用户后续各笔订单
    where f.cohort_month between '2017-01' and '2018-02' -- 保证至少具备 6 个完整后续观察月
      and m.order_year_month <= '2018-08'
    group by
        f.cohort_month,
        f.customer_unique_id,
        period_diff(
            cast(date_format(m.order_date, '%Y%m') as unsigned),
            cast(replace(f.cohort_month, '-', '') as unsigned)
        )                                            -- 同一用户同月多单按活跃 1 次计入
),
cohort_counts as (
    select
        cohort_month,                                -- 同期群月份
        count(distinct case when month_offset = 0 then customer_unique_id end) as cohort_users, -- M0 首单基数
        count(distinct case when month_offset = 1 then customer_unique_id end) as m1_users,     -- 第 1 个月复购人数
        count(distinct case when month_offset = 2 then customer_unique_id end) as m2_users,     -- 第 2 个月复购人数
        count(distinct case when month_offset = 3 then customer_unique_id end) as m3_users,     -- 第 3 个月复购人数
        count(distinct case when month_offset = 4 then customer_unique_id end) as m4_users,     -- 第 4 个月复购人数
        count(distinct case when month_offset = 5 then customer_unique_id end) as m5_users,     -- 第 5 个月复购人数
        count(distinct case when month_offset = 6 then customer_unique_id end) as m6_users      -- 第 6 个月复购人数
    from cohort_activity
    where month_offset between 0 and 6               -- 截取首月及后续 6 个月窗口
    group by cohort_month                            -- 按同期群聚合人数
)
select
    cohort_month,                                    -- 同期群年月
    cohort_users,                                    -- 当月新增首购人数
    round(m1_users * 100.0 / nullif(cohort_users, 0), 2) as m1_pct, -- 第 1 月留存率（%）
    round(m2_users * 100.0 / nullif(cohort_users, 0), 2) as m2_pct, -- 第 2 月留存率（%）
    round(m3_users * 100.0 / nullif(cohort_users, 0), 2) as m3_pct, -- 第 3 月留存率（%）
    round(m4_users * 100.0 / nullif(cohort_users, 0), 2) as m4_pct, -- 第 4 月留存率（%）
    round(m5_users * 100.0 / nullif(cohort_users, 0), 2) as m5_pct, -- 第 5 月留存率（%）
    round(m6_users * 100.0 / nullif(cohort_users, 0), 2) as m6_pct  -- 第 6 月留存率（%）
from cohort_counts
order by cohort_month;                               -- 按月份升序展示


/* 四、查询 3：卖家销售额集中度分层（CR10 / CR50 / Top 200 / 长尾卖家） */
with seller_kpi as (
    select
        oi.seller_id,                                -- 卖家唯一编号
        count(distinct oi.order_id)                  as order_cnt,  -- 卖家承接订单笔数
        round(sum(oi.price), 2)                      as seller_gmv, -- 卖家纯商品销售额
        round(
            count(distinct case when m.is_late_delivery = 1 then oi.order_id end)
            * 100.0 / nullif(count(distinct case when m.is_delivered = 1 then oi.order_id end), 0),
            2
        )                                            as late_rate_pct, -- 卖家签收单延迟率（%）
        round(avg(m.review_score), 2)                as avg_score      -- 卖家平均客户评分
    from olist_order_items oi
    inner join vw_orders_master m
        on oi.order_id = m.order_id                  -- 关联主宽表取得履约与评价表现
    group by oi.seller_id                            -- 按卖家聚合表现
),
seller_ranked as (
    select
        *,
        row_number() over (order by seller_gmv desc) as gmv_rank -- 按销售额从高到低排位
    from seller_kpi
),
tier_summary as (
    select
        case
            when gmv_rank <= 10 then '1_头部Top10 (CR10)'
            when gmv_rank <= 50 then '2_腰部Top11-50'
            when gmv_rank <= 200 then '3_中坚Top51-200'
            else '4_长尾卖家 (>200)'
        end                                          as seller_tier,  -- 卖家规模梯队
        count(*)                                     as seller_cnt,   -- 该梯队卖家数量
        round(sum(seller_gmv), 2)                    as tier_gmv,     -- 梯队总销售额
        round(avg(late_rate_pct), 2)                 as avg_late_rate_pct, -- 梯队均逾期率（%）
        round(avg(avg_score), 2)                     as avg_review_score   -- 梯队均客户评分
    from seller_ranked
    group by
        case
            when gmv_rank <= 10 then '1_头部Top10 (CR10)'
            when gmv_rank <= 50 then '2_腰部Top11-50'
            when gmv_rank <= 200 then '3_中坚Top51-200'
            else '4_长尾卖家 (>200)'
        end                                          -- 按规模梯队聚合
)
select
    seller_tier,                                     -- 卖家规模梯队名称
    seller_cnt,                                      -- 卖家数
    round(seller_cnt * 100.0 / sum(seller_cnt) over (), 2) as seller_share_pct, -- 卖家数占比（%）
    tier_gmv,                                        -- 梯队销售总额
    round(tier_gmv * 100.0 / nullif(sum(tier_gmv) over (), 0), 2) as gmv_share_pct, -- GMV 占比（%）
    avg_late_rate_pct,                               -- 平均逾期率（%）
    avg_review_score                                 -- 平均评分
from tier_summary
order by seller_tier;                                -- 按梯队顺序排列


/* 五、查询 4：尾部高风险卖家预警评分卡（签收单 >= 30，按差评率取前 20 名） */
select
    oi.seller_id,                                    -- 卖家唯一编号
    s.seller_state,                                  -- 卖家所在州代码
    count(distinct oi.order_id)                      as order_cnt,    -- 累计订单数
    round(sum(oi.price), 2)                          as seller_gmv,   -- 纯商品销售额
    round(
        sum(case when m.is_qualified_order = 1 then oi.price else 0 end)
        * 100.0 / nullif(sum(oi.price), 0),
        2
    )                                                as qualified_gmv_rate_pct, -- 合格 GMV 占比（%）
    round(
        count(distinct case when m.is_late_delivery = 1 then oi.order_id end)
        * 100.0 / nullif(count(distinct case when m.is_delivered = 1 then oi.order_id end), 0),
        2
    )                                                as late_rate_pct, -- 签收逾期率（%）
    round(
        count(distinct case when m.order_delivered_carrier_date > oi.shipping_limit_date then oi.order_id end)
        * 100.0 / nullif(count(distinct case when m.order_delivered_carrier_date is not null then oi.order_id end), 0),
        2
    )                                                as seller_ship_overdue_pct, -- 卖家自身超时发货率（%）
    round(avg(m.review_score), 2)                    as avg_review_score, -- 平均客户评分
    round(
        count(distinct case when m.review_score <= 2 then oi.order_id end)
        * 100.0 / nullif(count(distinct case when m.review_score is not null then oi.order_id end), 0),
        2
    )                                                as bad_review_1_2_pct, -- 1 至 2 星差评率（%）
    case
        when count(distinct case when m.review_score <= 2 then oi.order_id end)
             * 100.0 / nullif(count(distinct case when m.review_score is not null then oi.order_id end), 0) >= 25
          or count(distinct case when m.is_late_delivery = 1 then oi.order_id end)
             * 100.0 / nullif(count(distinct case when m.is_delivered = 1 then oi.order_id end), 0) >= 20
        then '高风险'
        when count(distinct case when m.review_score <= 2 then oi.order_id end)
             * 100.0 / nullif(count(distinct case when m.review_score is not null then oi.order_id end), 0) >= 15
          or count(distinct case when m.is_late_delivery = 1 then oi.order_id end)
             * 100.0 / nullif(count(distinct case when m.is_delivered = 1 then oi.order_id end), 0) >= 12
        then '关注'
        else '健康'
    end                                              as risk_level    -- 卖家风险等级评定
from olist_order_items oi
inner join vw_orders_master m
    on oi.order_id = m.order_id                      -- 关联主宽表取得履约与评价表现
inner join olist_sellers s
    on oi.seller_id = s.seller_id                    -- 关联卖家所在州信息
group by oi.seller_id, s.seller_state
having count(distinct oi.order_id) >= 30             -- 过滤接单量不足 30 单的新手或偶发卖家
order by bad_review_1_2_pct desc, late_rate_pct desc -- 按差评率与逾期率倒序排查尾部风险商家
limit 20;                                            -- 截取风险最突出的前 20 名卖家
