/*
 * 项目名称：多表电商全链路经营诊断、履约归因与口碑监控看板
 * 脚本名称：sql/02_load_data.sql
 * 脚本用途：从工作目录 data/raw/ 批量导入 8 张原始 CSV 至 olist_ecommerce 并核验行数
 * 执行顺序：第 2 步（在 sql/01_ddl.sql 之后执行；支持重复运行且不产生重复记录）
 */


/* 一、数据库与字符集配置 */
use olist_ecommerce;                                     -- 切换当前工作数据库
set names utf8mb4;                                       -- 统一会话通信字符集为 utf8mb4，防止葡语字符乱码


/* 二、清空历史数据（按子表到父表顺序清理，确保脚本可重复运行） */
set foreign_key_checks = 0;                              -- 临时关闭外键约束检查，允许清空关联表
truncate table olist_review_nlp_enriched;                -- 清空回写表：评论情绪与归因结果表
truncate table olist_order_reviews;                      -- 清空子表 4：订单评价明细表
truncate table olist_order_payments;                     -- 清空子表 3：订单支付明细表
truncate table olist_order_items;                        -- 清空子表 2：订单商品明细表
truncate table olist_orders;                             -- 清空子表 1：订单主事实表
truncate table olist_products;                           -- 清空主表 4：商品属性维度表
truncate table product_category_translation;             -- 清空主表 3：葡英类目映射表
truncate table olist_sellers;                            -- 清空主表 2：卖家信息维度表
truncate table olist_customers;                          -- 清空主表 1：客户信息维度表
set foreign_key_checks = 1;                              -- 恢复外键约束检查，保障数据关联一致性


/* 三、按父表到子表顺序导入 8 张原始 CSV 文件 */

/* 1. 导入客户维度表（预期 99,441 行，Unix LF 换行） */
load data infile
    'c:/Users/WeiRenXi/Desktop/workspace/olist-marketplace-operations-bi/data/raw/olist_customers_dataset.csv' -- 客户 CSV 完整路径
into table olist_customers                               -- 指定写入客户维度表
character set utf8mb4                                    -- 按 utf8mb4 编码解析文件
fields terminated by ','                                 -- 字段以英文逗号分隔
optionally enclosed by '"'                               -- 字符字段可选双引号包裹
lines terminated by '\n'                                 -- 该文件采用 Unix LF 换行符
ignore 1 lines (                                         -- 跳过首行英文表头
    customer_id,                                         -- 订单级客户编号
    customer_unique_id,                                  -- 真实自然人唯一编号
    customer_zip_code_prefix,                            -- 客户邮编前五位
    customer_city,                                       -- 客户所在城市
    customer_state                                       -- 客户所在州代码
);

/* 2. 导入卖家维度表（预期 3,095 行，Unix LF 换行） */
load data infile
    'c:/Users/WeiRenXi/Desktop/workspace/olist-marketplace-operations-bi/data/raw/olist_sellers_dataset.csv' -- 卖家 CSV 完整路径
into table olist_sellers                                 -- 指定写入卖家维度表
character set utf8mb4                                    -- 按 utf8mb4 编码解析文件
fields terminated by ','                                 -- 字段以英文逗号分隔
optionally enclosed by '"'                               -- 字符字段可选双引号包裹
lines terminated by '\n'                                 -- 该文件采用 Unix LF 换行符
ignore 1 lines (                                         -- 跳过首行英文表头
    seller_id,                                           -- 卖家唯一编号
    seller_zip_code_prefix,                              -- 卖家邮编前五位
    seller_city,                                         -- 卖家所在城市
    seller_state                                         -- 卖家所在州代码
);

/* 3. 导入葡英商品类目映射表（预期 71 行，Windows CRLF 换行） */
load data infile
    'c:/Users/WeiRenXi/Desktop/workspace/olist-marketplace-operations-bi/data/raw/product_category_name_translation.csv' -- 类目映射 CSV 路径
into table product_category_translation                  -- 指定写入类目映射表
character set utf8mb4                                    -- 按 utf8mb4 编码解析文件
fields terminated by ','                                 -- 字段以英文逗号分隔
optionally enclosed by '"'                               -- 字符字段可选双引号包裹
lines terminated by '\r\n'                               -- 该文件采用 Windows CRLF 换行符
ignore 1 lines (                                         -- 跳过带 UTF-8 BOM 的首行表头
    product_category_name,                               -- 葡萄牙语原始类目名
    product_category_name_english                        -- 对应的标准英文类目名
);

/* 4. 导入商品维度表（预期 32,951 行，含 610 条空类目与 2 条空尺寸记录） */
load data infile
    'c:/Users/WeiRenXi/Desktop/workspace/olist-marketplace-operations-bi/data/raw/olist_products_dataset.csv' -- 商品 CSV 完整路径
into table olist_products                                -- 指定写入商品维度表
character set utf8mb4                                    -- 按 utf8mb4 编码解析文件
fields terminated by ','                                 -- 字段以英文逗号分隔
optionally enclosed by '"'                               -- 字符字段可选双引号包裹
lines terminated by '\n'                                 -- 该文件采用 Unix LF 换行符
ignore 1 lines (                                         -- 跳过首行英文表头
    product_id,                                          -- 商品唯一编号
    @v_category_name,                                    -- 临时承接可能为空的类目名
    @v_name_lenght,                                      -- 临时承接可能为空的商品名长度
    @v_desc_lenght,                                      -- 临时承接可能为空的描述长度
    @v_photos_qty,                                       -- 临时承接可能为空的图片数量
    @v_weight_g,                                         -- 临时承接可能为空的商品重量
    @v_length_cm,                                        -- 临时承接可能为空的商品长度
    @v_height_cm,                                        -- 临时承接可能为空的商品高度
    @v_width_cm                                          -- 临时承接可能为空的商品宽度
)
set
    product_category_name      = nullif(@v_category_name, ''), -- 空字符串转为 SQL NULL
    product_name_lenght        = nullif(@v_name_lenght, ''),   -- 空字符串转为 SQL NULL
    product_description_lenght = nullif(@v_desc_lenght, ''),   -- 空字符串转为 SQL NULL
    product_photos_qty         = nullif(@v_photos_qty, ''),    -- 空字符串转为 SQL NULL
    product_weight_g           = nullif(@v_weight_g, ''),      -- 空字符串转为 SQL NULL
    product_length_cm          = nullif(@v_length_cm, ''),     -- 空字符串转为 SQL NULL
    product_height_cm          = nullif(@v_height_cm, ''),     -- 空字符串转为 SQL NULL
    product_width_cm           = nullif(@v_width_cm, '');      -- 空字符串转为 SQL NULL

/* 5. 导入订单主事实表（预期 99,441 行，含取消单及未送达单的时间戳空值） */
load data infile
    'c:/Users/WeiRenXi/Desktop/workspace/olist-marketplace-operations-bi/data/raw/olist_orders_dataset.csv' -- 订单主表 CSV 路径
into table olist_orders                                  -- 指定写入订单主事实表
character set utf8mb4                                    -- 按 utf8mb4 编码解析文件
fields terminated by ','                                 -- 字段以英文逗号分隔
optionally enclosed by '"'                               -- 字符字段可选双引号包裹
lines terminated by '\n'                                 -- 该文件采用 Unix LF 换行符
ignore 1 lines (                                         -- 跳过首行英文表头
    order_id,                                            -- 订单唯一编号
    customer_id,                                         -- 关联客户编号
    order_status,                                        -- 订单当前状态
    order_purchase_timestamp,                            -- 客户下单时间
    @v_approved_at,                                      -- 临时承接可能为空的付款审核时间
    @v_delivered_carrier,                                -- 临时承接可能为空的承运商揽收时间
    @v_delivered_customer,                               -- 临时承接可能为空的客户签收时间
    order_estimated_delivery_date                        -- 承诺预计送达时间
)
set
    order_approved_at             = nullif(@v_approved_at, ''),        -- 空字符串转为 SQL NULL
    order_delivered_carrier_date  = nullif(@v_delivered_carrier, ''),  -- 空字符串转为 SQL NULL
    order_delivered_customer_date = nullif(@v_delivered_customer, ''); -- 空字符串转为 SQL NULL

/* 6. 导入订单商品明细表（预期 112,650 行，Unix LF 换行） */
load data infile
    'c:/Users/WeiRenXi/Desktop/workspace/olist-marketplace-operations-bi/data/raw/olist_order_items_dataset.csv' -- 商品明细 CSV 路径
into table olist_order_items                             -- 指定写入订单商品明细表
character set utf8mb4                                    -- 按 utf8mb4 编码解析文件
fields terminated by ','                                 -- 字段以英文逗号分隔
optionally enclosed by '"'                               -- 字符字段可选双引号包裹
lines terminated by '\n'                                 -- 该文件采用 Unix LF 换行符
ignore 1 lines (                                         -- 跳过首行英文表头
    order_id,                                            -- 所属订单编号
    order_item_id,                                       -- 订单内商品序号
    product_id,                                          -- 关联商品编号
    seller_id,                                           -- 关联卖家编号
    shipping_limit_date,                                 -- 最晚发货时限
    price,                                               -- 单件商品售价
    freight_value                                        -- 单件商品运费
);

/* 7. 导入订单支付明细表（预期 103,886 行，Unix LF 换行） */
load data infile
    'c:/Users/WeiRenXi/Desktop/workspace/olist-marketplace-operations-bi/data/raw/olist_order_payments_dataset.csv' -- 支付明细 CSV 路径
into table olist_order_payments                          -- 指定写入订单支付明细表
character set utf8mb4                                    -- 按 utf8mb4 编码解析文件
fields terminated by ','                                 -- 字段以英文逗号分隔
optionally enclosed by '"'                               -- 字符字段可选双引号包裹
lines terminated by '\n'                                 -- 该文件采用 Unix LF 换行符
ignore 1 lines (                                         -- 跳过首行英文表头
    order_id,                                            -- 所属订单编号
    payment_sequential,                                  -- 支付流水序号
    payment_type,                                        -- 支付方式分类
    payment_installments,                                -- 分期付款期数
    payment_value                                        -- 该笔支付金额
);

/* 8. 导入订单评价明细表（预期 99,224 行；正文含引号内换行符与转义双引号，必须指定 escaped by '"'） */
load data infile
    'c:/Users/WeiRenXi/Desktop/workspace/olist-marketplace-operations-bi/data/raw/olist_order_reviews_dataset.csv' -- 评价明细 CSV 路径
into table olist_order_reviews                           -- 指定写入订单评价明细表
character set utf8mb4                                    -- 按 utf8mb4 编码解析文件
fields terminated by ','                                 -- 字段以英文逗号分隔
optionally enclosed by '"'                               -- 字符字段可选双引号包裹
escaped by '"'                                           -- 标准 CSV 规范：双写引号转义，避免正文中反斜杠报错
lines terminated by '\r\n'                               -- 该文件记录边界采用 Windows CRLF 换行符
ignore 1 lines (                                         -- 跳过首行英文表头
    review_id,                                           -- 评价唯一编号
    order_id,                                            -- 所属订单编号
    review_score,                                        -- 客户评分（1 至 5 星）
    @v_title,                                            -- 临时承接可能为空的评价标题
    @v_message,                                          -- 临时承接可能为空的评价正文
    review_creation_date,                                -- 评价邀请发送时间
    review_answer_timestamp                              -- 客户提交评价时间
)
set
    review_comment_title   = nullif(@v_title, ''),       -- 空标题转为 SQL NULL
    review_comment_message = nullif(@v_message, '');     -- 空正文转为 SQL NULL


/* 四、导入行数完整性核验（全部显示 OK 即表示 8 张基础表无损导入完成） */
select
    'olist_customers' as table_name,
    count(*)          as actual_rows,
    99441             as expected_rows,
    case when count(*) = 99441 then 'OK' else 'MISMATCH' end as check_status
from olist_customers
union all
select
    'olist_sellers',
    count(*),
    3095,
    case when count(*) = 3095 then 'OK' else 'MISMATCH' end
from olist_sellers
union all
select
    'product_category_translation',
    count(*),
    71,
    case when count(*) = 71 then 'OK' else 'MISMATCH' end
from product_category_translation
union all
select
    'olist_products',
    count(*),
    32951,
    case when count(*) = 32951 then 'OK' else 'MISMATCH' end
from olist_products
union all
select
    'olist_orders',
    count(*),
    99441,
    case when count(*) = 99441 then 'OK' else 'MISMATCH' end
from olist_orders
union all
select
    'olist_order_items',
    count(*),
    112650,
    case when count(*) = 112650 then 'OK' else 'MISMATCH' end
from olist_order_items
union all
select
    'olist_order_payments',
    count(*),
    103886,
    case when count(*) = 103886 then 'OK' else 'MISMATCH' end
from olist_order_payments
union all
select
    'olist_order_reviews',
    count(*),
    99224,
    case when count(*) = 99224 then 'OK' else 'MISMATCH' end
from olist_order_reviews;
