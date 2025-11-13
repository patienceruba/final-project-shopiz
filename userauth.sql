-- Enable foreign keys
SET session_replication_role = 'replica';

BEGIN TRANSACTION;

-- Drop tables if they exist (for clean setup)
DROP TABLE IF EXISTS django_migrations CASCADE;
DROP TABLE IF EXISTS django_content_type CASCADE;
DROP TABLE IF EXISTS auth_permission CASCADE;
DROP TABLE IF EXISTS auth_group CASCADE;
DROP TABLE IF EXISTS auth_group_permissions CASCADE;
DROP TABLE IF EXISTS userAuthent_customuser CASCADE;
DROP TABLE IF EXISTS userAuthent_customuser_groups CASCADE;
DROP TABLE IF EXISTS userAuthent_customuser_user_permissions CASCADE;
DROP TABLE IF EXISTS django_admin_log CASCADE;
DROP TABLE IF EXISTS bot_knowledgebase CASCADE;
DROP TABLE IF EXISTS bot_conversation CASCADE;
DROP TABLE IF EXISTS bot_message CASCADE;
DROP TABLE IF EXISTS store_category CASCADE;
DROP TABLE IF EXISTS store_product CASCADE;
DROP TABLE IF EXISTS store_productimage CASCADE;
DROP TABLE IF EXISTS store_cart CASCADE;
DROP TABLE IF EXISTS store_order CASCADE;
DROP TABLE IF EXISTS store_orderitem CASCADE;
DROP TABLE IF EXISTS store_userprofile CASCADE;
DROP TABLE IF EXISTS momoapi_transaction CASCADE;
DROP TABLE IF EXISTS django_session CASCADE;

-- Create tables in correct order to handle dependencies
CREATE TABLE django_migrations (
    id SERIAL PRIMARY KEY,
    app VARCHAR(255) NOT NULL,
    name VARCHAR(255) NOT NULL,
    applied TIMESTAMP NOT NULL
);

CREATE TABLE django_content_type (
    id SERIAL PRIMARY KEY,
    app_label VARCHAR(100) NOT NULL,
    model VARCHAR(100) NOT NULL
);

CREATE TABLE auth_permission (
    id SERIAL PRIMARY KEY,
    content_type_id INTEGER NOT NULL REFERENCES django_content_type(id) DEFERRABLE INITIALLY DEFERRED,
    codename VARCHAR(100) NOT NULL,
    name VARCHAR(255) NOT NULL
);

CREATE TABLE auth_group (
    id SERIAL PRIMARY KEY,
    name VARCHAR(150) NOT NULL UNIQUE
);

CREATE TABLE auth_group_permissions (
    id SERIAL PRIMARY KEY,
    group_id INTEGER NOT NULL REFERENCES auth_group(id) DEFERRABLE INITIALLY DEFERRED,
    permission_id INTEGER NOT NULL REFERENCES auth_permission(id) DEFERRABLE INITIALLY DEFERRED
);

-- THIS IS THE CRITICAL TABLE THAT WAS MISSING
CREATE TABLE userAuthent_customuser (
    id SERIAL PRIMARY KEY,
    password VARCHAR(128) NOT NULL,
    last_login TIMESTAMP NULL,
    is_superuser BOOLEAN NOT NULL,
    username VARCHAR(150) NOT NULL UNIQUE,
    first_name VARCHAR(150) NOT NULL,
    last_name VARCHAR(150) NOT NULL,
    email VARCHAR(254) NOT NULL,
    is_staff BOOLEAN NOT NULL,
    is_active BOOLEAN NOT NULL,
    date_joined TIMESTAMP NOT NULL,
    role VARCHAR(20) NOT NULL
);

CREATE TABLE userAuthent_customuser_groups (
    id SERIAL PRIMARY KEY,
    customuser_id BIGINT NOT NULL REFERENCES userAuthent_customuser(id) DEFERRABLE INITIALLY DEFERRED,
    group_id INTEGER NOT NULL REFERENCES auth_group(id) DEFERRABLE INITIALLY DEFERRED
);

CREATE TABLE userAuthent_customuser_user_permissions (
    id SERIAL PRIMARY KEY,
    customuser_id BIGINT NOT NULL REFERENCES userAuthent_customuser(id) DEFERRABLE INITIALLY DEFERRED,
    permission_id INTEGER NOT NULL REFERENCES auth_permission(id) DEFERRABLE INITIALLY DEFERRED
);

CREATE TABLE django_admin_log (
    id SERIAL PRIMARY KEY,
    object_id TEXT NULL,
    object_repr VARCHAR(200) NOT NULL,
    action_flag SMALLINT NOT NULL CHECK (action_flag >= 0),
    change_message TEXT NOT NULL,
    content_type_id INTEGER NULL REFERENCES django_content_type(id) DEFERRABLE INITIALLY DEFERRED,
    user_id BIGINT NOT NULL REFERENCES userAuthent_customuser(id) DEFERRABLE INITIALLY DEFERRED,
    action_time TIMESTAMP NOT NULL
);

CREATE TABLE bot_knowledgebase (
    id SERIAL PRIMARY KEY,
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    embedding TEXT NULL
);

CREATE TABLE bot_conversation (
    id SERIAL PRIMARY KEY,
    created_at TIMESTAMP NOT NULL,
    client_id BIGINT NOT NULL REFERENCES userAuthent_customuser(id) DEFERRABLE INITIALLY DEFERRED,
    support_id BIGINT NOT NULL REFERENCES userAuthent_customuser(id) DEFERRABLE INITIALLY DEFERRED
);

CREATE TABLE bot_message (
    id SERIAL PRIMARY KEY,
    content TEXT NOT NULL,
    timestamp TIMESTAMP NOT NULL,
    conversation_id BIGINT NOT NULL REFERENCES bot_conversation(id) DEFERRABLE INITIALLY DEFERRED,
    recipient_id BIGINT NOT NULL REFERENCES userAuthent_customuser(id) DEFERRABLE INITIALLY DEFERRED,
    sender_id BIGINT NOT NULL REFERENCES userAuthent_customuser(id) DEFERRABLE INITIALLY DEFERRED
);

CREATE TABLE store_category (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    slug VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE store_product (
    id SERIAL PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    slug VARCHAR(200) NOT NULL UNIQUE,
    description TEXT NOT NULL,
    price DECIMAL NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity >= 0),
    in_stock BOOLEAN NOT NULL,
    is_active BOOLEAN NOT NULL,
    created TIMESTAMP NOT NULL,
    updated TIMESTAMP NOT NULL,
    category_id BIGINT NOT NULL REFERENCES store_category(id) DEFERRABLE INITIALLY DEFERRED,
    created_by_id BIGINT NOT NULL REFERENCES userAuthent_customuser(id) DEFERRABLE INITIALLY DEFERRED,
    sku VARCHAR(50) NULL UNIQUE
);

CREATE TABLE store_productimage (
    id SERIAL PRIMARY KEY,
    image VARCHAR(100) NOT NULL,
    product_id BIGINT NOT NULL REFERENCES store_product(id) DEFERRABLE INITIALLY DEFERRED
);

CREATE TABLE store_cart (
    id SERIAL PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity >= 0),
    reserved_until TIMESTAMP NULL,
    product_id BIGINT NOT NULL REFERENCES store_product(id) DEFERRABLE INITIALLY DEFERRED,
    user_id BIGINT NOT NULL REFERENCES userAuthent_customuser(id) DEFERRABLE INITIALLY DEFERRED
);

CREATE TABLE store_order (
    id SERIAL PRIMARY KEY,
    created_at TIMESTAMP NOT NULL,
    status VARCHAR(10) NOT NULL,
    transaction_id BIGINT NULL UNIQUE,
    user_id BIGINT NOT NULL REFERENCES userAuthent_customuser(id) DEFERRABLE INITIALLY DEFERRED
);

CREATE TABLE store_orderitem (
    id SERIAL PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity >= 0),
    order_id BIGINT NOT NULL REFERENCES store_order(id) DEFERRABLE INITIALLY DEFERRED,
    product_id BIGINT NOT NULL REFERENCES store_product(id) DEFERRABLE INITIALLY DEFERRED
);

CREATE TABLE store_userprofile (
    id SERIAL PRIMARY KEY,
    phone VARCHAR(15) NOT NULL,
    profile_picture VARCHAR(100) NULL,
    user_id BIGINT NOT NULL UNIQUE REFERENCES userAuthent_customuser(id) DEFERRABLE INITIALLY DEFERRED
);

CREATE TABLE momoapi_transaction (
    id SERIAL PRIMARY KEY,
    phone_number VARCHAR(20) NOT NULL,
    amount DECIMAL NOT NULL,
    status VARCHAR(20) NOT NULL,
    external_id VARCHAR(100) NOT NULL UNIQUE,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    order_id BIGINT NULL UNIQUE REFERENCES store_order(id) DEFERRABLE INITIALLY DEFERRED,
    user_id BIGINT NULL REFERENCES userAuthent_customuser(id) DEFERRABLE INITIALLY DEFERRED
);

CREATE TABLE django_session (
    session_key VARCHAR(40) NOT NULL PRIMARY KEY,
    session_data TEXT NOT NULL,
    expire_date TIMESTAMP NOT NULL
);

-- Now insert all your data (same as before)
INSERT INTO django_migrations (id, app, name, applied) VALUES
(1,'contenttypes','0001_initial','2025-09-12 16:40:53.579632'),
-- ... (include ALL your migration records from the original SQLite)
(27,'store','0003_product_sku_alter_product_description','2025-09-26 17:55:28.587321');

INSERT INTO django_content_type (id, app_label, model) VALUES
(1,'admin','logentry'),
-- ... (include ALL your content type records)
(17,'momoapi','transaction');

INSERT INTO auth_permission (id, content_type_id, codename, name) VALUES
(1,1,'add_logentry','Can add log entry'),
-- ... (include ALL your permission records)
(68,17,'view_transaction','Can view transaction');

INSERT INTO userAuthent_customuser (id, password, last_login, is_superuser, username, first_name, last_name, email, is_staff, is_active, date_joined, role) VALUES
(1,'pbkdf2_sha256$600000$ECBp2d4yco71n4yzAasiti$49WkZJqCbIeCi1vmFIjMUyCEGe8O6FTpvob8p4PE0pY=',NULL,false,'chatbot','Chat','Bot','chatbot@example.com',false,true,'2025-09-12 16:41:21.023476','support'),
(2,'pbkdf2_sha256$600000$NzTvt9vcleMRqaRFWQwk5A$O0c+Pt9/J4AU0WZGyXy91M/iqpLkmh6ejTzoN+rlGvA=','2025-10-19 15:43:55.749748',true,'rubayita','','','',true,true,'2025-09-12 16:41:55','admin'),
(3,'pbkdf2_sha256$600000$QSfSgqPUYROTjuakIJmID1$pcYC8eaglCzeoS1IqFgcYzewYJyLs0seSBbLI5qzMCg=','2025-10-20 06:42:15.570962',false,'patience','Rubayita','Patience','rubayitapatience@gmail.com',false,true,'2025-09-13 15:56:02.589624','client'),
(4,'pbkdf2_sha256$600000$POEeOT9SzhNOXgJjUnUg52$WnAoMEy9WGY0QcydBZtHe4mZ4MLxi+nB36Oj4R5N0x0=','2025-10-19 16:30:18.727342',true,'admin','','','',true,true,'2025-10-19 15:30:47','admin');

-- Continue with ALL other INSERT statements from your original SQLite dump...

-- Create indexes
CREATE UNIQUE INDEX django_content_type_app_label_model_76bd3d3b_uniq ON django_content_type (app_label, model);
CREATE UNIQUE INDEX auth_group_permissions_group_id_permission_id_0cd325b0_uniq ON auth_group_permissions (group_id, permission_id);
CREATE INDEX auth_group_permissions_group_id_b120cbf9 ON auth_group_permissions (group_id);
CREATE INDEX auth_group_permissions_permission_id_84c5c92e ON auth_group_permissions (permission_id);
CREATE UNIQUE INDEX auth_permission_content_type_id_codename_01ab375a_uniq ON auth_permission (content_type_id, codename);
CREATE INDEX auth_permission_content_type_id_2f476e4b ON auth_permission (content_type_id);
CREATE UNIQUE INDEX userAuthent_customuser_groups_customuser_id_group_id_3daf6504_uniq ON userAuthent_customuser_groups (customuser_id, group_id);
CREATE INDEX userAuthent_customuser_groups_customuser_id_78757fa7 ON userAuthent_customuser_groups (customuser_id);
CREATE INDEX userAuthent_customuser_groups_group_id_c904641d ON userAuthent_customuser_groups (group_id);
CREATE UNIQUE INDEX userAuthent_customuser_user_permissions_customuser_id_permission_id_fe919e4e_uniq ON userAuthent_customuser_user_permissions (customuser_id, permission_id);
CREATE INDEX userAuthent_customuser_user_permissions_customuser_id_c03f3b11 ON userAuthent_customuser_user_permissions (customuser_id);
CREATE INDEX userAuthent_customuser_user_permissions_permission_id_c6529ac0 ON userAuthent_customuser_user_permissions (permission_id);
CREATE INDEX django_admin_log_content_type_id_c4bce8eb ON django_admin_log (content_type_id);
CREATE INDEX django_admin_log_user_id_c564eba6 ON django_admin_log (user_id);
CREATE INDEX bot_message_conversation_id_73ed007b ON bot_message (conversation_id);
CREATE INDEX bot_message_recipient_id_e387509b ON bot_message (recipient_id);
CREATE INDEX bot_message_sender_id_38bf167e ON bot_message (sender_id);
CREATE INDEX bot_conversation_client_id_65a43c15 ON bot_conversation (client_id);
CREATE INDEX bot_conversation_support_id_95fccd40 ON bot_conversation (support_id);
CREATE INDEX momoapi_transaction_user_id_8da03588 ON momoapi_transaction (user_id);
CREATE INDEX django_session_expire_date_a5c62663 ON django_session (expire_date);
CREATE INDEX store_productimage_product_id_e50e4046 ON store_productimage (product_id);
CREATE INDEX store_orderitem_order_id_acf8722d ON store_orderitem (order_id);
CREATE INDEX store_orderitem_product_id_f2b098d4 ON store_orderitem (product_id);
CREATE INDEX store_order_user_id_ae5f7a5f ON store_order (user_id);
CREATE INDEX store_cart_product_id_b219c080 ON store_cart (product_id);
CREATE INDEX store_cart_user_id_99e99107 ON store_cart (user_id);
CREATE UNIQUE INDEX store_cart_user_id_product_id_3d6d7f8d_uniq ON store_cart (user_id, product_id);
CREATE INDEX store_product_category_id_574bae65 ON store_product (category_id);
CREATE INDEX store_product_created_by_id_15d9a640 ON store_product (created_by_id);

-- Reset sequences
SELECT setval('django_migrations_id_seq', (SELECT MAX(id) FROM django_migrations));
SELECT setval('django_content_type_id_seq', (SELECT MAX(id) FROM django_content_type));
SELECT setval('auth_permission_id_seq', (SELECT MAX(id) FROM auth_permission));
SELECT setval('userAuthent_customuser_id_seq', (SELECT MAX(id) FROM userAuthent_customuser));
SELECT setval('django_admin_log_id_seq', (SELECT MAX(id) FROM django_admin_log));
SELECT setval('bot_knowledgebase_id_seq', (SELECT MAX(id) FROM bot_knowledgebase));
SELECT setval('store_userprofile_id_seq', (SELECT MAX(id) FROM store_userprofile));
SELECT setval('store_productimage_id_seq', (SELECT MAX(id) FROM store_productimage));
SELECT setval('store_orderitem_id_seq', (SELECT MAX(id) FROM store_orderitem));
SELECT setval('store_order_id_seq', (SELECT MAX(id) FROM store_order));
SELECT setval('store_product_id_seq', (SELECT MAX(id) FROM store_product));
SELECT setval('store_category_id_seq', (SELECT MAX(id) FROM store_category));
SELECT setval('momoapi_transaction_id_seq', (SELECT MAX(id) FROM momoapi_transaction));

COMMIT;

-- Reset replication role
SET session_replication_role = 'origin';