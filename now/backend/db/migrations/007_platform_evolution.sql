CREATE TABLE IF NOT EXISTS platform_policy (
    policy_key VARCHAR(60) PRIMARY KEY,
    policy_value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS virtual_wallet (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    owner_type VARCHAR(20) NOT NULL,
    owner_id BIGINT NOT NULL,
    balance DECIMAL(18,2) NOT NULL DEFAULT 0,
    frozen DECIMAL(18,2) NOT NULL DEFAULT 0,
    bonus DECIMAL(18,2) NOT NULL DEFAULT 0,
    debt DECIMAL(18,2) NOT NULL DEFAULT 0,
    interest DECIMAL(18,8) NOT NULL DEFAULT 0,
    debt_since DATE,
    interest_date DATE,
    UNIQUE KEY uk_wallet_owner (owner_type,owner_id)
);

CREATE TABLE IF NOT EXISTS wallet_transaction (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    business_key VARCHAR(150) NOT NULL UNIQUE,
    type VARCHAR(30) NOT NULL,
    from_wallet_id BIGINT,
    to_wallet_id BIGINT,
    amount DECIMAL(18,2) NOT NULL,
    fee DECIMAL(18,2) NOT NULL DEFAULT 0,
    bonus DECIMAL(18,2) NOT NULL DEFAULT 0,
    borrowed DECIMAL(18,2) NOT NULL DEFAULT 0,
    order_id BIGINT,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    KEY idx_wallet_from (from_wallet_id,id),
    KEY idx_wallet_to (to_wallet_id,id),
    KEY idx_wallet_order (order_id,type),
    FOREIGN KEY (from_wallet_id) REFERENCES virtual_wallet(id),
    FOREIGN KEY (to_wallet_id) REFERENCES virtual_wallet(id)
);

CREATE TABLE IF NOT EXISTS points_account (
    user_id BIGINT PRIMARY KEY,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS points_batch (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    user_id BIGINT NOT NULL,
    original_points INT NOT NULL,
    remaining INT NOT NULL,
    expires_at TIMESTAMP NOT NULL,
    source VARCHAR(30) NOT NULL,
    reference_key VARCHAR(150) NOT NULL UNIQUE,
    KEY idx_points_expiry (user_id,expires_at,id),
    FOREIGN KEY (user_id) REFERENCES points_account(user_id)
);

CREATE TABLE IF NOT EXISTS points_operation (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    user_id BIGINT NOT NULL,
    kind VARCHAR(30) NOT NULL,
    source VARCHAR(30),
    reference_key VARCHAR(150) NOT NULL,
    points_delta INT NOT NULL,
    description VARCHAR(200) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_points_operation (user_id,kind,reference_key),
    KEY idx_points_history (user_id,id)
);

CREATE TABLE IF NOT EXISTS points_allocation (
    user_id BIGINT NOT NULL,
    reference_key VARCHAR(150) NOT NULL,
    batch_id BIGINT NOT NULL,
    amount INT NOT NULL,
    PRIMARY KEY (user_id,reference_key,batch_id),
    FOREIGN KEY (batch_id) REFERENCES points_batch(id)
);

CREATE TABLE IF NOT EXISTS points_rule (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(100) NOT NULL,
    source VARCHAR(30) NOT NULL,
    points_per_yuan DECIMAL(10,4) NOT NULL DEFAULT 0,
    fixed_points INT NOT NULL DEFAULT 0,
    minimum_amount DECIMAL(18,2) NOT NULL DEFAULT 0,
    validity_days INT NOT NULL,
    priority INT NOT NULL DEFAULT 0,
    starts_at TIMESTAMP,
    ends_at TIMESTAMP,
    enabled BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS points_event (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    event_key VARCHAR(150) NOT NULL UNIQUE,
    user_id BIGINT NOT NULL,
    source VARCHAR(30) NOT NULL,
    amount DECIMAL(18,2) NOT NULL,
    reward_points INT,
    reward_validity_days INT,
    reward_description VARCHAR(150),
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    attempts INT NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_error VARCHAR(300),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    KEY idx_event_pending (status,id)
);

CREATE TABLE IF NOT EXISTS points_product (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(100) NOT NULL,
    points_cost INT NOT NULL,
    stock INT NOT NULL,
    enabled BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS points_redemption (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    user_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    address_id BIGINT NOT NULL,
    product_name VARCHAR(100) NOT NULL,
    points_cost INT NOT NULL,
    request_key VARCHAR(80) NOT NULL,
    address_snapshot VARCHAR(600) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_redemption_request (user_id,request_key)
);

INSERT INTO points_rule(name,source,points_per_yuan,fixed_points,minimum_amount,validity_days,priority,enabled)
SELECT '完成订单奖励','ORDER',1,0,0,30,0,TRUE
WHERE NOT EXISTS (SELECT 1 FROM platform_policy WHERE policy_key='evolution_initialized');
INSERT INTO points_rule(name,source,points_per_yuan,fixed_points,minimum_amount,validity_days,priority,enabled)
SELECT '订单评价奖励','REVIEW',0,10,0,30,0,TRUE
WHERE NOT EXISTS (SELECT 1 FROM platform_policy WHERE policy_key='evolution_initialized');
INSERT INTO points_rule(name,source,points_per_yuan,fixed_points,minimum_amount,validity_days,priority,enabled)
SELECT '每日签到','ACTIVITY',0,5,0,15,0,TRUE
WHERE NOT EXISTS (SELECT 1 FROM platform_policy WHERE policy_key='evolution_initialized');
INSERT INTO points_product(name,points_cost,stock,enabled)
SELECT '环保餐具套装',200,100,TRUE
WHERE NOT EXISTS (SELECT 1 FROM platform_policy WHERE policy_key='evolution_initialized');
INSERT IGNORE INTO platform_policy(policy_key,policy_value) VALUES('evolution_initialized','true');
