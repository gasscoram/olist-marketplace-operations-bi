/*
 * 项目名称：多表电商全链路经营诊断、履约归因与口碑监控看板
 * 脚本名称：sql/01_ddl.sql
 * 脚本用途：幂等创建数据库 olist_ecommerce、8 张核心业务表及 1 张 NLP 回写结果表
 * 执行顺序：第 1 步（支持重复执行，按主表到子表的依赖顺序建表）
 */

/* 一、创建数据库与字符集配置 */
create database if not exists olist_ecommerce       -- 若数据库不存在则创建
    default character set utf8mb4                   -- 默认字符集为 utf8mb4
    collate utf8mb4_unicode_ci;                     -- 默认排序规则（不区分大小写）

use olist_ecommerce;                                -- 切换当前工作数据库
set names utf8mb4;                                  -- 统一会话字符集，防止乱码


/* 二、按主表到子表顺序创建 8 张原始业务表 */

/* 表 1：客户维度表 */
create table if not exists olist_customers (        -- 若客户维度表不存在则创建
    -- 订单级客户编号（每次下单生成新ID）；必填
    customer_id              varchar(32) not null comment '订单级客户ID（主键）',
    -- 真实自然人唯一标识（用于准确识别跨单复购）；必填
    customer_unique_id       varchar(32) not null comment '真实自然人唯一ID',
    -- 客户所在地区邮编前五位；允许为空
    customer_zip_code_prefix varchar(10) null     comment '客户邮编前缀',
    -- 客户所在城市名称；允许为空
    customer_city            varchar(80) null     comment '客户城市',
    -- 客户所在州属简写（如 SP/RJ）；允许为空
    customer_state           varchar(10) null     comment '客户州属代码',
    primary key (customer_id),                      -- 设置客户编号为主键
    index idx_cust_unique (customer_unique_id),     -- 自然人编号索引，加速复购归并
    index idx_cust_state (customer_state)           -- 州属索引，加速地域分布统计
) engine=innodb                                     -- 使用 InnoDB 存储引擎
  default charset=utf8mb4                           -- 表默认字符集为 utf8mb4
  collate=utf8mb4_unicode_ci                        -- 表默认排序规则
  comment='客户信息维度表';                         -- 数据表业务备注

/* 表 2：卖家维度表 */
create table if not exists olist_sellers (          -- 若卖家维度表不存在则创建
    seller_id              varchar(32) not null comment '卖家唯一ID（主键）', -- 主键，必填
    seller_zip_code_prefix varchar(10) null     comment '卖家邮编前缀',       -- 允许为空
    seller_city            varchar(80) null     comment '卖家城市',           -- 允许为空
    seller_state           varchar(10) null     comment '卖家州属代码',       -- 允许为空
    primary key (seller_id),                        -- 设置卖家编号为主键
    index idx_seller_state (seller_state)           -- 卖家州属索引，加速区域履约分析
) engine=innodb                                     -- 使用 InnoDB 存储引擎
  default charset=utf8mb4                           -- 表默认字符集为 utf8mb4
  collate=utf8mb4_unicode_ci                        -- 表默认排序规则
  comment='卖家信息维度表';                         -- 数据表业务备注

/* 表 3：葡英商品类目映射表 */
create table if not exists product_category_translation ( -- 若类目映射表不存在则创建
    -- 葡萄牙语原始商品类目名称；必填
    product_category_name         varchar(100) not null comment '葡语类目名（主键）',
    -- 对应的标准英文商品类目名称；必填
    product_category_name_english varchar(100) not null comment '英文类目名',
    primary key (product_category_name)             -- 设置葡语类目为主键
) engine=innodb                                     -- 使用 InnoDB 存储引擎
  default charset=utf8mb4                           -- 表默认字符集为 utf8mb4
  collate=utf8mb4_unicode_ci                        -- 表默认排序规则
  comment='商品类目葡英映射维度表';                 -- 数据表业务备注

/* 表 4：商品维度表 */
create table if not exists olist_products (         -- 若商品维度表不存在则创建
    product_id                 varchar(32)  not null comment '商品唯一ID（主键）', -- 必填
    -- 葡萄牙语类目名（原始存在 610 件空值，允许为空）
    product_category_name      varchar(100) null     comment '葡语商品类目',
    -- 商品名称字符长度（保留原始字段名 lenght）；允许为空
    product_name_lenght        int          null     comment '商品名长度',
    -- 商品描述字符长度；允许为空
    product_description_lenght int          null     comment '商品描述长度',
    product_photos_qty         int          null     comment '商品展示图数量', -- 允许为空
    product_weight_g           int          null     comment '商品重量（克）', -- 允许为空
    product_length_cm          int          null     comment '商品长度（厘米）', -- 允许为空
    product_height_cm          int          null     comment '商品高度（厘米）', -- 允许为空
    product_width_cm           int          null     comment '商品宽度（厘米）', -- 允许为空
    primary key (product_id),                       -- 设置商品编号为主键
    index idx_prod_cat (product_category_name)      -- 类目索引，加速类目映射与聚合
) engine=innodb                                     -- 使用 InnoDB 存储引擎
  default charset=utf8mb4                           -- 表默认字符集为 utf8mb4
  collate=utf8mb4_unicode_ci                        -- 表默认排序规则
  comment='商品属性维度表';                         -- 数据表业务备注

/* 表 5：订单主事实表 */
create table if not exists olist_orders (           -- 若订单主表不存在则创建
    order_id                      varchar(32) not null comment '订单ID（主键）',   -- 必填
    -- 关联客户维度表的外键；必填
    customer_id                   varchar(32) not null comment '订单级客户ID（外键）',
    -- 订单当前状态（delivered/shipped/canceled 等）；必填
    order_status                  varchar(30) not null comment '订单状态',
    order_purchase_timestamp      datetime    not null comment '下单时间',         -- 必填
    -- 付款审核通过时间（部分取消单为空）
    order_approved_at             datetime    null     comment '付款审核时间',
    -- 交给物流承运商揽收时间（未发货或取消单为空）
    order_delivered_carrier_date  datetime    null     comment '承运商揽收时间',
    -- 客户实际签收送达时间（未送达或取消单为空）
    order_delivered_customer_date datetime    null     comment '实际送达客户时间',
    -- 下单时承诺预计送达时间；必填
    order_estimated_delivery_date datetime    not null comment '承诺预计送达时间',
    primary key (order_id),                         -- 设置订单编号为主键
    index idx_ord_customer (customer_id),           -- 客户编号索引，加速关联自然人
    index idx_ord_status (order_status),            -- 订单状态索引
    index idx_ord_purchase (order_purchase_timestamp), -- 下单时间索引，加速月度趋势
    constraint fk_orders_customer                   -- 外键约束：关联客户维度表
        foreign key (customer_id)                   -- 本表关联列：customer_id
        references olist_customers (customer_id)    -- 引用客户表主键
) engine=innodb                                     -- 使用 InnoDB 存储引擎
  default charset=utf8mb4                           -- 表默认字符集为 utf8mb4
  collate=utf8mb4_unicode_ci                        -- 表默认排序规则
  comment='订单主事实表';                           -- 数据表业务备注

/* 表 6：订单商品明细表 */
create table if not exists olist_order_items (      -- 若订单商品明细表不存在则创建
    order_id            varchar(32)    not null comment '订单ID（复合主键）',     -- 必填
    order_item_id       int            not null comment '订单内商品序号（复合主键）', -- 必填
    product_id          varchar(32)    not null comment '商品ID（外键）',         -- 必填
    seller_id           varchar(32)    not null comment '卖家ID（外键）',         -- 必填
    shipping_limit_date datetime       not null comment '卖家最晚发货期限',       -- 必填
    price               decimal(10, 2) not null comment '商品售价（巴西雷亚尔）', -- 定点数
    freight_value       decimal(10, 2) not null comment '单件运费（巴西雷亚尔）', -- 定点数
    -- 复合主键：同一订单购买多件商品时由序号区分
    primary key (order_id, order_item_id),
    index idx_oi_product (product_id),              -- 商品编号索引
    index idx_oi_seller (seller_id),                -- 卖家编号索引，加速卖家评分卡
    constraint fk_oi_order                          -- 外键约束：关联订单主表
        foreign key (order_id)                      -- 本表关联列：order_id
        references olist_orders (order_id),         -- 引用订单主表主键
    constraint fk_oi_product                        -- 外键约束：关联商品维度表
        foreign key (product_id)                    -- 本表关联列：product_id
        references olist_products (product_id),     -- 引用商品表主键
    constraint fk_oi_seller                         -- 外键约束：关联卖家维度表
        foreign key (seller_id)                     -- 本表关联列：seller_id
        references olist_sellers (seller_id)        -- 引用卖家表主键
) engine=innodb                                     -- 使用 InnoDB 存储引擎
  default charset=utf8mb4                           -- 表默认字符集为 utf8mb4
  collate=utf8mb4_unicode_ci                        -- 表默认排序规则
  comment='订单商品明细事实表';                     -- 数据表业务备注

/* 表 7：订单支付明细表（单笔订单可能拆分多笔支付） */
create table if not exists olist_order_payments (   -- 若订单支付明细表不存在则创建
    order_id             varchar(32)    not null comment '订单ID（复合主键）',   -- 必填
    payment_sequential   int            not null comment '支付流水序号（复合主键）', -- 必填
    payment_type         varchar(30)    not null comment '支付方式（信用卡/券等）', -- 必填
    payment_installments int            not null comment '分期付款期数',         -- 必填
    payment_value        decimal(10, 2) not null comment '该笔支付金额（雷亚尔）', -- 定点数
    -- 复合主键：防止同一订单多笔拆分支付冲突
    primary key (order_id, payment_sequential),
    index idx_pay_type (payment_type),              -- 支付方式索引
    constraint fk_pay_order                         -- 外键约束：关联订单主表
        foreign key (order_id)                      -- 本表关联列：order_id
        references olist_orders (order_id)          -- 引用订单主表主键
) engine=innodb                                     -- 使用 InnoDB 存储引擎
  default charset=utf8mb4                           -- 表默认字符集为 utf8mb4
  collate=utf8mb4_unicode_ci                        -- 表默认排序规则
  comment='订单支付流水明细表';                     -- 数据表业务备注

/* 表 8：订单评价明细表（注意同 review_id 可能对应多笔订单，须用复合主键） */
create table if not exists olist_order_reviews (    -- 若订单评价明细表不存在则创建
    review_id               varchar(32)  not null comment '评价ID（复合主键）',   -- 必填
    order_id                varchar(32)  not null comment '订单ID（复合主键）',   -- 必填
    review_score            tinyint      not null comment '客户评分（1至5星）',   -- 必填
    review_comment_title    varchar(100) null     comment '评价标题（葡语）',     -- 允许为空
    review_comment_message  text         null     comment '评价正文（葡语）',     -- 允许为空
    review_creation_date    datetime     not null comment '平台发送评价邀请时间', -- 必填
    review_answer_timestamp datetime     not null comment '客户提交评价时间',     -- 必填
    -- 采用复合主键避免 789 条跨单复用 review_id 导致导入冲突
    primary key (review_id, order_id),
    index idx_rev_order (order_id),                 -- 订单编号索引，加速关联订单评分
    index idx_rev_score (review_score),             -- 评分索引
    constraint fk_rev_order                         -- 外键约束：关联订单主表
        foreign key (order_id)                      -- 本表关联列：order_id
        references olist_orders (order_id)          -- 引用订单主表主键
) engine=innodb                                     -- 使用 InnoDB 存储引擎
  default charset=utf8mb4                           -- 表默认字符集为 utf8mb4
  collate=utf8mb4_unicode_ci                        -- 表默认排序规则
  comment='订单评价与评论文本明细表';               -- 数据表业务备注


/* 三、创建文本口碑 NLP 回写结果表（供 Python 葡语情感与差评原因分类结果回写） */
create table if not exists olist_review_nlp_enriched ( -- 若回写结果表不存在则创建
    review_id         varchar(32)    not null comment '评价ID（复合主键）',       -- 必填
    order_id          varchar(32)    not null comment '订单ID（复合主键）',       -- 必填
    review_score      tinyint        not null comment '原始客户评分（1至5星）',   -- 必填
    sentiment_score   decimal(5, 4)  not null comment '情绪得分（0极负面~1极正面）', -- 定点数
    sentiment_label   varchar(20)    not null comment '情绪分类（负面/中性/正面）', -- 必填
    complaint_reason  varchar(50)    not null comment '差评一级原因分类',         -- 必填
    tag_source        varchar(30)    not null comment '打标方式（规则词典/人工抽检校准）', -- 必填
    updated_at        datetime       not null comment '回写更新时间',             -- 必填
    primary key (review_id, order_id),              -- 复合主键与评价表严格一一对应
    index idx_nlp_order (order_id),                 -- 订单编号索引，加速与订单宽表联动
    index idx_nlp_reason (complaint_reason),        -- 差评原因索引，加速根因分布聚合
    constraint fk_nlp_order                         -- 外键约束：关联订单主表
        foreign key (order_id)                      -- 本表关联列：order_id
        references olist_orders (order_id)          -- 引用订单主表主键
) engine=innodb                                     -- 使用 InnoDB 存储引擎
  default charset=utf8mb4                           -- 表默认字符集为 utf8mb4
  collate=utf8mb4_unicode_ci                        -- 表默认排序规则
  comment='评论情绪打分与差评归因回写表';           -- 数据表业务备注


/* 四、校验建表结果 */
show tables;                                        -- 列出全部数据表，确认共生成 9 张表
