CREATE TABLE IF NOT EXISTS loyalty_profile (
    user_id BIGINT PRIMARY KEY,
    membership_level VARCHAR(20) NOT NULL DEFAULT 'NORMAL',
    birthday DATE,
    FOREIGN KEY (user_id) REFERENCES users(id)
);
CREATE TABLE IF NOT EXISTS loyalty_reward_claim (
    user_id BIGINT NOT NULL,
    source VARCHAR(30) NOT NULL,
    reference_key VARCHAR(150) NOT NULL,
    PRIMARY KEY(user_id,source,reference_key)
);
CREATE TABLE IF NOT EXISTS membership_purchase (
    user_id BIGINT NOT NULL,
    request_key VARCHAR(80) NOT NULL,
    membership_level VARCHAR(20) NOT NULL,
    amount DECIMAL(18,2) NOT NULL,
    expires_at TIMESTAMP NOT NULL,
    PRIMARY KEY(user_id,request_key)
);
CREATE TABLE IF NOT EXISTS points_frozen_reward (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    user_id BIGINT NOT NULL,
    amount INT NOT NULL,
    source VARCHAR(30) NOT NULL,
    reference_key VARCHAR(150) NOT NULL UNIQUE,
    expires_at TIMESTAMP NOT NULL,
    FOREIGN KEY (user_id) REFERENCES points_account(user_id),
    KEY idx_frozen_user(user_id,expires_at)
);
CREATE TABLE IF NOT EXISTS points_expiry_notice (
    user_id BIGINT NOT NULL,
    batch_id BIGINT NOT NULL,
    PRIMARY KEY(user_id,batch_id)
);
CREATE TABLE IF NOT EXISTS wallet_loan (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    wallet_id BIGINT NOT NULL,
    payment_key VARCHAR(150) NOT NULL UNIQUE,
    principal DECIMAL(18,2) NOT NULL,
    outstanding DECIMAL(18,2) NOT NULL,
    borrowed_on DATE NOT NULL,
    due_date DATE NOT NULL,
    daily_rate DECIMAL(10,8) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    KEY idx_loan_wallet(wallet_id,id),
    FOREIGN KEY(wallet_id) REFERENCES virtual_wallet(id)
);
CREATE TABLE IF NOT EXISTS points_lottery_draw (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    user_id BIGINT NOT NULL,
    month_key VARCHAR(7) NOT NULL,
    request_key VARCHAR(80) NOT NULL,
    membership_level VARCHAR(20) NOT NULL,
    prize_name VARCHAR(100) NOT NULL,
    points_awarded INT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_lottery_request(user_id,request_key),
    KEY idx_lottery_quota(user_id,month_key)
);
CREATE TABLE IF NOT EXISTS points_promotion (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(100) NOT NULL,
    description VARCHAR(500) NOT NULL,
    minimum_level VARCHAR(20) NOT NULL,
    minimum_amount DECIMAL(18,2) NOT NULL,
    maximum_amount DECIMAL(18,2),
    food_ids TEXT NOT NULL,
    multiplier DECIMAL(8,3) NOT NULL,
    priority INT NOT NULL,
    starts_at TIMESTAMP,
    ends_at TIMESTAMP,
    enabled BOOLEAN NOT NULL DEFAULT TRUE
);
INSERT INTO points_promotion(name,description,minimum_level,minimum_amount,maximum_amount,food_ids,multiplier,priority,enabled)
SELECT '钻石会员满200双倍积分','钻石会员订单实付满200元，可获得双倍消费积分','DIAMOND',200,NULL,'[]',2,10,TRUE
WHERE NOT EXISTS(SELECT 1 FROM platform_policy WHERE policy_key='optional_initialized');
INSERT IGNORE INTO platform_policy(policy_key,policy_value) VALUES('optional_initialized','true');
