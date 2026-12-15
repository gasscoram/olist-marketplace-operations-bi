/*
 * 项目名称：多表电商全链路经营诊断、履约归因与口碑监控看板
 * 脚本名称：sql/08_load_nlp_enriched.sql
 * 脚本用途：将 Python 产出的 9.87 万条评价情绪得分与差评根因结果表安全回写至 MySQL，并与业务视图联动核验
 * 执行顺序：第 8 步（在 python/01_nlp_review_enrichment.py 运行之后执行；支持重复运行）
 */


/* 一、数据库与字符集配置 */
use olist_ecommerce;                                     -- 切换当前工作数据库
set names utf8mb4;                                       -- 统一会话通信字符集为 utf8mb4


/* 二、清空历史回写结果并导入最新 NLP 成果表 */
truncate table olist_review_nlp_enriched;                -- 清空回写表确保脚本可重复运行

load data infile
    'c:/Users/WeiRenXi/Desktop/workspace/olist-marketplace-operations-bi/data/processed/olist_review_nlp_enriched.csv' -- 回写 CSV 完整路径
into table olist_review_nlp_enriched                     -- 指定写入评价情绪与归因结果表
character set utf8mb4                                    -- 按 utf8mb4 编码解析中文与字符
fields terminated by ','                                 -- 字段以英文逗号分隔
optionally enclosed by '"'                               -- 字符字段可选双引号包裹
lines terminated by '\n'                                 -- 采用标准 LF 换行符
ignore 1 lines (                                         -- 跳过首行英文表头
    review_id,                                           -- 评价唯一编号
    order_id,                                            -- 关联订单编号
    review_score,                                        -- 原始客户评分
    sentiment_score,                                     -- 情绪得分（0 极负面 ~ 1 极正面）
    sentiment_label,                                     -- 情绪标签（正面/中性/负面）
    complaint_reason,                                    -- 差评一级根因分类
    tag_source,                                          -- 打标方式
    updated_at                                           -- 回写更新时间
);


/* 三、查询 1：核验回写总行数与情绪标签分布 */
select
    sentiment_label,                                 -- 情绪三分类标签
    count(*)                                         as review_cnt, -- 评价数量
    round(count(*) * 100.0 / sum(count(*)) over (), 2) as share_pct, -- 占比（%）
    round(avg(sentiment_score), 4)                   as avg_sentiment_score, -- 平均情绪得分
    round(avg(review_score), 2)                      as avg_star_score       -- 平均原始星级
from olist_review_nlp_enriched
group by sentiment_label
order by review_cnt desc;


/* 四、查询 2：联动视图核验（差评一级根因 × 订单真实逾期率） */
select
    complaint_reason,                                -- 差评根因类别
    count(*)                                         as review_cnt,    -- 评价总数
    round(count(*) * 100.0 / sum(count(*)) over (), 2) as share_pct,   -- 占全部差评比例（%）
    round(
        sum(case when is_late_delivery = 1 then 1 else 0 end) * 100.0
        / nullif(sum(case when is_delivered = 1 then 1 else 0 end), 0),
        2
    )                                                as late_delivery_rate_pct, -- 该类投诉对应订单的实际逾期率（%）
    round(avg(item_gmv), 2)                          as avg_order_gmv  -- 涉及订单平均商品金额（雷亚尔）
from vw_bi_reviews_with_nlp
where review_score <= 2                              -- 聚焦 1 至 2 星严重差评
  and has_text_comment = 1                           -- 聚焦留下具体文字原因的评论
group by complaint_reason
order by review_cnt desc;
