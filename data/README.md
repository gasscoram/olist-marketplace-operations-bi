# Olist 多表电商数据集说明与治理清单（Data Dictionary & Dirty Data Audit）

## 1. 数据来源与业务背景
- **数据名称**：Brazilian E-Commerce Public Dataset by Olist（巴西多商家在线电商真实运营公开数据）
- **核心规模**：**8 张核心业务表**，覆盖 **99,441 笔订单**、**112,650 条商品明细**、**103,886 条支付流水**、**99,224 条订单评价**（含 **42,687 条文字评论**）、**32,951 件商品**与 **3,095 名卖家**。

## 2. 八张核心表清单
| 表名（英文） | 业务中文名 | 行数 | 主键（PK） | 核心用途 |
| :--- | :--- | :--- | :--- | :--- |
| `olist_customers` | 客户维度表 | 99,441 | `customer_id` | 关联订单与真实自然人标识 `customer_unique_id` |
| `olist_sellers` | 卖家维度表 | 3,095 | `seller_id` | 记录卖家所在城市与州属，支撑卖家评分卡与集中度分析 |
| `product_category_translation` | 类目多语种映射表 | 71 | `product_category_name` | 将葡萄牙语商品类目映射为标准化英文/中文业务类目 |
| `olist_products` | 商品维度表 | 32,951 | `product_id` | 记录商品类目及尺寸重量等物理属性 |
| `olist_orders` | 订单主事实表 | 99,441 | `order_id` | 记录订单状态及下单、付款、发货、送达、预计送达时间戳 |
| `olist_order_items` | 订单商品明细表 | 112,650 | `(order_id, order_item_id)` | 记录单件商品售价、运费与关联卖家 |
| `olist_order_payments` | 订单支付明细表 | 103,886 | `(order_id, payment_sequential)` | 记录支付方式、分期数与拆分支付金额 |
| `olist_order_reviews` | 订单评价明细表 | 99,224 | `(review_id, order_id)` | 记录 1–5 星评分及葡萄牙语评论标题与正文 |

*(注：另在库中预建 `olist_review_nlp_enriched` 结果表，用于承接 Python 葡语词典规则情感打分、差评原因分类与人工抽检校准结果回写。)*

## 3. 生产级脏数据问题清单（本项目核心治理对象）
1. **单笔订单拆分支付导致 `JOIN` 金额重复膨胀**：同一订单可使用多张信用卡或代金券分拆支付（`103,886` 条支付流水对应 `99,441` 笔订单），直接将 `olist_orders` 与 `olist_order_payments`、`olist_order_items` 连表会产生笛卡尔膨胀。
2. **订单生命周期时间戳空值**：共 `160` 笔无审批时间、`1,783` 笔无承运商揽收时间、`2,965` 笔无客户签收时间（含取消订单、未履约在途单）。
3. **同一自然人拥有多个 `customer_id`**：Olist 每下一笔订单生成一个新的 `customer_id`，直接按 `customer_id` 统计复购率会严重失真，必须归并至 `customer_unique_id`。
4. **多语种类目映射缺失与空值**：`610` 件商品原始类目为空，另有 2 个真实葡语类目（`pc_gamer`、`portateis_cozinha_e_preparadores_de_alimentos`）在官方映射表中缺失。
5. **评价主键跨单复用与换行文本**：`olist_order_reviews` 中有 `789` 条 `review_id` 对应多笔订单，须采用 `(review_id, order_id)` 复合主键，且评论正文内含双引号与换行符。

## 4. 本地导入注意事项（MySQL 8.4 + Navicat）
沿用项目 1 已配置好的 MySQL `secure-file-priv=""` 与工作目录读取权限（`NETWORK SERVICE` 只读授权）即可直接在 Navicat 中运行 `sql/02_load_data.sql` 读取 `data/raw/`。
