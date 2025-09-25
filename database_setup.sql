-- =============================================================================
-- 数据库1: 电商数据库 (ecommerce_db1)
-- =============================================================================

-- 创建数据库
CREATE DATABASE ecommerce_db1;
\c ecommerce_db1;

-- 用户表
CREATE TABLE users (
    user_id SERIAL PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    full_name VARCHAR(100),
    phone VARCHAR(20),
    registration_date DATE DEFAULT CURRENT_DATE,
    last_login TIMESTAMP,
    status VARCHAR(20) DEFAULT 'active'
);

-- 商品表
CREATE TABLE products (
    product_id SERIAL PRIMARY KEY,
    product_name VARCHAR(200) NOT NULL,
    category VARCHAR(50),
    brand VARCHAR(50),
    price DECIMAL(10,2),
    stock_quantity INTEGER DEFAULT 0,
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 订单表
CREATE TABLE orders (
    order_id SERIAL PRIMARY KEY,
    customer_id INTEGER REFERENCES users(user_id),
    order_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    total_amount DECIMAL(10,2),
    order_status VARCHAR(30) DEFAULT 'pending',
    shipping_address TEXT,
    payment_method VARCHAR(30)
);

-- 订单详情表
CREATE TABLE order_items (
    item_id SERIAL PRIMARY KEY,
    order_id INTEGER REFERENCES orders(order_id),
    product_id INTEGER REFERENCES products(product_id),
    quantity INTEGER,
    unit_price DECIMAL(10,2),
    subtotal DECIMAL(10,2)
);

-- 客户地址表
CREATE TABLE customer_addresses (
    address_id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(user_id),
    address_type VARCHAR(20) DEFAULT 'home',
    street_address TEXT,
    city VARCHAR(50),
    state VARCHAR(50),
    postal_code VARCHAR(20),
    country VARCHAR(50) DEFAULT 'China'
);

-- 插入模拟数据

-- 用户数据
INSERT INTO users (username, email, full_name, phone, registration_date, last_login, status) VALUES
('john_chen', 'john.chen@email.com', '陈志强', '13888888801', '2024-01-15', '2024-12-01 10:30:00', 'active'),
('mary_wang', 'mary.wang@email.com', '王小雨', '13999999901', '2024-02-20', '2024-11-28 15:45:00', 'active'),
('david_li', 'david.li@email.com', '李大伟', '13777777701', '2024-03-10', '2024-11-30 09:20:00', 'active'),
('susan_zhang', 'susan.zhang@email.com', '张淑芬', '13666666601', '2024-04-05', '2024-12-02 14:10:00', 'active'),
('mike_liu', 'mike.liu@email.com', '刘明科', '13555555501', '2024-05-12', '2024-11-29 20:15:00', 'inactive'),
('lisa_zhou', 'lisa.zhou@email.com', '周丽莎', '13444444401', '2024-06-18', '2024-12-01 11:50:00', 'active'),
('tom_xu', 'tom.xu@email.com', '徐天明', '13333333301', '2024-07-25', '2024-11-27 16:30:00', 'active'),
('jenny_gao', 'jenny.gao@email.com', '高珍妮', '13222222201', '2024-08-30', '2024-12-02 12:40:00', 'active');

-- 商品数据
INSERT INTO products (product_name, category, brand, price, stock_quantity, description) VALUES
('iPhone 15 Pro', '电子产品', 'Apple', 8999.00, 50, '最新款iPhone，配备A17 Pro芯片'),
('MacBook Air M3', '电子产品', 'Apple', 9999.00, 30, '轻薄便携的笔记本电脑'),
('Sony WH-1000XM5', '电子产品', 'Sony', 2299.00, 100, '降噪无线耳机'),
('Nike Air Max 270', '运动服装', 'Nike', 899.00, 200, '舒适透气的运动鞋'),
('Adidas Ultraboost 22', '运动服装', 'Adidas', 1299.00, 150, '专业跑步鞋'),
('Zara连衣裙', '服装', 'Zara', 299.00, 80, '时尚女性连衣裙'),
('Uniqlo羽绒服', '服装', 'Uniqlo', 599.00, 120, '轻薄保暖羽绒服'),
('小米13 Ultra', '电子产品', '小米', 5999.00, 75, '专业摄影手机'),
('华为MateBook X Pro', '电子产品', '华为', 7999.00, 40, '高性能轻薄笔记本'),
('戴森V15吸尘器', '家电', 'Dyson', 4299.00, 25, '强力无线吸尘器');

-- 订单数据
INSERT INTO orders (customer_id, order_date, total_amount, order_status, shipping_address, payment_method) VALUES
(1, '2024-11-15 14:30:00', 8999.00, 'completed', '北京市朝阳区建国路1号', 'credit_card'),
(2, '2024-11-20 10:15:00', 1198.00, 'completed', '上海市浦东新区陆家嘴环路1000号', 'alipay'),
(3, '2024-11-22 16:45:00', 9999.00, 'shipped', '广州市天河区珠江新城花城大道1号', 'wechat_pay'),
(1, '2024-11-25 09:20:00', 599.00, 'processing', '北京市朝阳区建国路1号', 'credit_card'),
(4, '2024-11-28 13:10:00', 2299.00, 'completed', '深圳市南山区科技园南区1号', 'alipay'),
(5, '2024-11-30 11:25:00', 1798.00, 'cancelled', '杭州市西湖区文三路1号', 'wechat_pay'),
(6, '2024-12-01 15:40:00', 4299.00, 'shipped', '成都市锦江区春熙路1号', 'credit_card'),
(7, '2024-12-02 08:55:00', 899.00, 'processing', '南京市鼓楼区中山路1号', 'alipay');

-- 订单详情数据
INSERT INTO order_items (order_id, product_id, quantity, unit_price, subtotal) VALUES
(1, 1, 1, 8999.00, 8999.00),
(2, 4, 1, 899.00, 899.00),
(2, 6, 1, 299.00, 299.00),
(3, 2, 1, 9999.00, 9999.00),
(4, 7, 1, 599.00, 599.00),
(5, 3, 1, 2299.00, 2299.00),
(6, 10, 1, 4299.00, 4299.00),
(7, 4, 1, 899.00, 899.00);

-- 客户地址数据
INSERT INTO customer_addresses (user_id, address_type, street_address, city, state, postal_code, country) VALUES
(1, 'home', '建国路1号', '北京', '北京市', '100001', 'China'),
(1, 'office', '中关村大街2号', '北京', '北京市', '100080', 'China'),
(2, 'home', '陆家嘴环路1000号', '上海', '上海市', '200120', 'China'),
(3, 'home', '珠江新城花城大道1号', '广州', '广东省', '510000', 'China'),
(4, 'home', '科技园南区1号', '深圳', '广东省', '518000', 'China'),
(5, 'home', '文三路1号', '杭州', '浙江省', '310000', 'China'),
(6, 'home', '春熙路1号', '成都', '四川省', '610000', 'China'),
(7, 'home', '中山路1号', '南京', '江苏省', '210000', 'China'),
(8, 'home', '五四大街1号', '青岛', '山东省', '266000', 'China');

-- =============================================================================
-- 数据库2: 零售数据库 (retail_db2)  
-- =============================================================================

-- 创建数据库
CREATE DATABASE retail_db2;
\c retail_db2;

-- 客户表 (注意：字段名略有不同，模拟语义相似但物理不同的情况)
CREATE TABLE customers (
    customer_id SERIAL PRIMARY KEY,
    client_name VARCHAR(100) NOT NULL,
    email_address VARCHAR(100) UNIQUE,
    contact_phone VARCHAR(25),
    registration_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    account_status VARCHAR(15) DEFAULT 'enabled',
    birth_date DATE,
    gender VARCHAR(10)
);

-- 商品目录表
CREATE TABLE item_catalog (
    item_id SERIAL PRIMARY KEY,
    item_name VARCHAR(250) NOT NULL,
    product_category VARCHAR(60),
    manufacturer VARCHAR(60),
    retail_price DECIMAL(12,2),
    available_stock INTEGER DEFAULT 0,
    item_description TEXT,
    added_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    weight DECIMAL(6,2)
);

-- 销售记录表
CREATE TABLE sales_transactions (
    transaction_id SERIAL PRIMARY KEY,
    buyer_id INTEGER REFERENCES customers(customer_id),
    sale_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    transaction_total DECIMAL(12,2),
    payment_status VARCHAR(25) DEFAULT 'pending',
    delivery_address TEXT,
    payment_type VARCHAR(25),
    discount_applied DECIMAL(8,2) DEFAULT 0.00
);

-- 销售明细表
CREATE TABLE transaction_details (
    detail_id SERIAL PRIMARY KEY,
    transaction_id INTEGER REFERENCES sales_transactions(transaction_id),
    item_id INTEGER REFERENCES item_catalog(item_id),
    sold_quantity INTEGER,
    selling_price DECIMAL(10,2),
    line_total DECIMAL(12,2)
);

-- 供应商表
CREATE TABLE suppliers (
    supplier_id SERIAL PRIMARY KEY,
    supplier_name VARCHAR(100) NOT NULL,
    contact_person VARCHAR(80),
    supplier_email VARCHAR(100),
    supplier_phone VARCHAR(25),
    supplier_address TEXT,
    contract_start DATE,
    contract_end DATE
);

-- 库存表
CREATE TABLE inventory (
    inventory_id SERIAL PRIMARY KEY,
    item_id INTEGER REFERENCES item_catalog(item_id),
    supplier_id INTEGER REFERENCES suppliers(supplier_id),
    stock_level INTEGER DEFAULT 0,
    reorder_point INTEGER DEFAULT 10,
    last_restocked DATE,
    warehouse_location VARCHAR(50)
);

-- 插入模拟数据

-- 客户数据
INSERT INTO customers (client_name, email_address, contact_phone, registration_time, account_status, birth_date, gender) VALUES
('陈志强', 'zhiqiang.chen@retail.com', '+86-138-8888-8801', '2024-01-20 09:15:00', 'enabled', '1988-03-15', 'male'),
('王小雨', 'xiaoyu.wang@retail.com', '+86-139-9999-9901', '2024-02-25 14:22:00', 'enabled', '1992-07-20', 'female'),
('李大伟', 'dawei.li@retail.com', '+86-137-7777-7701', '2024-03-15 16:30:00', 'enabled', '1985-11-10', 'male'),
('张淑芬', 'shufen.zhang@retail.com', '+86-136-6666-6601', '2024-04-10 11:45:00', 'enabled', '1990-05-25', 'female'),
('刘明科', 'mingke.liu@retail.com', '+86-135-5555-5501', '2024-05-18 13:20:00', 'disabled', '1987-09-08', 'male'),
('周丽莎', 'lisa.zhou@retail.com', '+86-134-4444-4401', '2024-06-22 10:10:00', 'enabled', '1991-12-12', 'female'),
('徐天明', 'tianming.xu@retail.com', '+86-133-3333-3301', '2024-07-30 15:55:00', 'enabled', '1989-04-18', 'male'),
('高珍妮', 'jenny.gao@retail.com', '+86-132-2222-2201', '2024-09-05 12:35:00', 'enabled', '1993-08-30', 'female'),
('赵建华', 'jianhua.zhao@retail.com', '+86-131-1111-1101', '2024-10-12 09:40:00', 'enabled', '1986-02-14', 'male'),
('孙美丽', 'meili.sun@retail.com', '+86-130-0000-0001', '2024-11-08 17:25:00', 'enabled', '1994-06-06', 'female');

-- 商品目录数据  
INSERT INTO item_catalog (item_name, product_category, manufacturer, retail_price, available_stock, item_description, weight) VALUES
('苹果iPhone 15 Pro Max', '智能手机', 'Apple Inc.', 9999.00, 45, '旗舰级智能手机，钛金属设计', 221.0),
('三星Galaxy S24 Ultra', '智能手机', 'Samsung', 8499.00, 35, 'Android旗舰手机，S Pen支持', 233.0),
('华为P60 Pro', '智能手机', '华为技术', 6999.00, 60, '专业摄影手机，徕卡镜头', 200.0),
('戴尔XPS 13', '笔记本电脑', 'Dell', 7999.00, 25, '超轻薄笔记本电脑', 1200.0),
('联想ThinkPad X1', '笔记本电脑', 'Lenovo', 8999.00, 20, '商务笔记本电脑', 1340.0),
('AirPods Pro 2代', '音频设备', 'Apple Inc.', 1999.00, 120, '主动降噪无线耳机', 50.8),
('BOSE QuietComfort 45', '音频设备', 'Bose', 2199.00, 80, '头戴式降噪耳机', 238.0),
('Nike Air Force 1', '运动鞋', 'Nike', 799.00, 180, '经典篮球鞋', 450.0),
('Adidas Stan Smith', '运动鞋', 'Adidas', 699.00, 200, '经典网球鞋', 380.0),
('小米空气净化器4', '家电', '小米科技', 1299.00, 50, '智能空气净化器', 4200.0);

-- 供应商数据
INSERT INTO suppliers (supplier_name, contact_person, supplier_email, supplier_phone, supplier_address, contract_start, contract_end) VALUES
('苹果中国供应链', '李经理', 'supply@apple.com.cn', '+86-400-666-8800', '上海市浦东新区苹果大厦', '2024-01-01', '2025-12-31'),
('三星电子中国', '王总监', 'china@samsung.com', '+86-400-810-5858', '北京市朝阳区三星大厦', '2024-01-01', '2025-12-31'),
('华为供应商', '张部长', 'supply@huawei.com', '+86-755-28780808', '深圳市龙岗区华为基地', '2024-01-01', '2025-12-31'),
('戴尔中国', '刘主管', 'china@dell.com', '+86-800-858-2969', '厦门市戴尔工业园', '2024-01-01', '2025-12-31'),
('联想集团', '陈经理', 'supply@lenovo.com', '+86-400-990-8888', '北京市海淀区联想大厦', '2024-01-01', '2025-12-31');

-- 销售记录数据
INSERT INTO sales_transactions (buyer_id, sale_date, transaction_total, payment_status, delivery_address, payment_type, discount_applied) VALUES
(1, '2024-11-18 10:30:00', 9999.00, 'completed', '北京市海淀区中关村大街1号', 'credit_card', 0.00),
(2, '2024-11-22 14:15:00', 8499.00, 'completed', '上海市静安区南京西路1000号', 'alipay', 500.00),
(3, '2024-11-25 16:45:00', 6999.00, 'shipped', '广州市越秀区中山五路1号', 'wechat_pay', 0.00),
(1, '2024-11-28 09:20:00', 1999.00, 'processing', '北京市海淀区中关村大街1号', 'credit_card', 100.00),
(4, '2024-12-01 11:30:00', 2199.00, 'completed', '深圳市福田区华强北路1号', 'alipay', 0.00),
(5, '2024-12-02 13:45:00', 1498.00, 'cancelled', '杭州市西湖区文一西路1号', 'wechat_pay', 200.00),
(6, '2024-12-02 15:20:00', 7999.00, 'shipped', '成都市武侯区人民南路1号', 'credit_card', 0.00),
(7, '2024-12-03 08:10:00', 1499.00, 'processing', '南京市秦淮区中山南路1号', 'alipay', 0.00);

-- 销售明细数据
INSERT INTO transaction_details (transaction_id, item_id, sold_quantity, selling_price, line_total) VALUES
(1, 1, 1, 9999.00, 9999.00),
(2, 2, 1, 8499.00, 8499.00),
(3, 3, 1, 6999.00, 6999.00),
(4, 6, 1, 1999.00, 1999.00),
(5, 7, 1, 2199.00, 2199.00),
(6, 4, 1, 7999.00, 7999.00),
(7, 8, 1, 799.00, 799.00),
(7, 9, 1, 699.00, 699.00);

-- 库存数据
INSERT INTO inventory (item_id, supplier_id, stock_level, reorder_point, last_restocked, warehouse_location) VALUES
(1, 1, 45, 10, '2024-11-01', 'A区-001'),
(2, 2, 35, 10, '2024-10-28', 'A区-002'),
(3, 3, 60, 15, '2024-11-05', 'A区-003'),
(4, 4, 25, 5, '2024-10-25', 'B区-001'),
(5, 5, 20, 5, '2024-10-30', 'B区-002'),
(6, 1, 120, 20, '2024-11-10', 'C区-001'),
(7, 1, 80, 15, '2024-11-08', 'C区-002'),
(8, 1, 180, 30, '2024-11-15', 'D区-001'),
(9, 2, 200, 35, '2024-11-12', 'D区-002'),
(10, 3, 50, 10, '2024-11-20', 'E区-001');