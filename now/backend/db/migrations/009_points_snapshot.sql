-- MySQL 8: upgrade databases created before 007 included reward snapshots.
-- NULL denotes a legacy event. A calculated reward of zero is final.
SET @event_ddl = IF(EXISTS (
    SELECT 1 FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'points_event' AND column_name = 'reward_points'
), 'SELECT 1', 'ALTER TABLE points_event ADD COLUMN reward_points INT,
    ADD COLUMN reward_validity_days INT, ADD COLUMN reward_description VARCHAR(150)');
PREPARE event_upgrade FROM @event_ddl;
EXECUTE event_upgrade;
DEALLOCATE PREPARE event_upgrade;

SET @operation_ddl = IF(EXISTS (
    SELECT 1 FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'points_operation' AND column_name = 'source'
), 'SELECT 1', 'ALTER TABLE points_operation ADD COLUMN source VARCHAR(30)');
PREPARE operation_upgrade FROM @operation_ddl;
EXECUTE operation_upgrade;
DEALLOCATE PREPARE operation_upgrade;
