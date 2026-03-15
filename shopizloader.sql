-- bot_and_products_postgresql.sql
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

BEGIN;

-- -- Drop existing tables if they exist
-- DROP TABLE IF EXISTS store_cart CASCADE;
-- DROP TABLE IF EXISTS store_orderitem CASCADE;
-- DROP TABLE IF EXISTS store_order CASCADE;
-- DROP TABLE IF EXISTS store_productimage CASCADE;
-- DROP TABLE IF EXISTS store_product CASCADE;
-- DROP TABLE IF EXISTS store_category CASCADE;
-- DROP TABLE IF EXISTS bot_message CASCADE;
-- DROP TABLE IF EXISTS bot_conversation CASCADE;
-- DROP TABLE IF EXISTS bot_knowledgebase CASCADE;

-- -- Store category table
-- CREATE TABLE store_category (
--     id SERIAL PRIMARY KEY,
--     name VARCHAR(100) NOT NULL,
--     slug VARCHAR(100) NOT NULL UNIQUE
-- );

-- INSERT INTO store_category VALUES
-- (1,'electronics','electronics'),
-- (2,'Furniture','furniture'),
-- (3,'fashion','fashion'),
-- (4,'Hair and beauty','hair and beauty');

-- -- Store product table
-- CREATE TABLE store_product (
--     id SERIAL PRIMARY KEY,
--     title VARCHAR(200) NOT NULL,
--     slug VARCHAR(200) NOT NULL UNIQUE,
--     description TEXT NOT NULL,
--     price DECIMAL NOT NULL,
--     quantity INTEGER NOT NULL CHECK (quantity >= 0),
--     in_stock BOOLEAN NOT NULL,
--     is_active BOOLEAN NOT NULL,
--     created TIMESTAMP NOT NULL,
--     updated TIMESTAMP NOT NULL,
--     category_id BIGINT NOT NULL,
--     created_by_id BIGINT NOT NULL,
--     sku VARCHAR(50) NULL UNIQUE
-- );

-- INSERT INTO store_product VALUES
-- (1,'Hp elitebook 865','laptop','120 GB of SSD  16BG Memory',125000,2,true,true,'2025-09-12 17:11:34.451601','2025-10-19 17:46:16.698102',1,2,'None'),
-- (2,'Brender','brender','juice making machine',3454,122,true,true,'2025-09-14 00:02:26.421426','2025-10-19 16:10:29.371336',1,2,'brn'),
-- (3,'VR equipment','vr-equipment','Visual reality with high definition',566,4,true,true,'2025-09-14 00:06:31.290091','2025-10-19 14:18:03.842786',1,2,'vr');

-- -- Store product image table
-- CREATE TABLE store_productimage (
--     id SERIAL PRIMARY KEY,
--     image VARCHAR(100) NOT NULL,
--     product_id BIGINT NOT NULL
-- );

-- INSERT INTO store_productimage VALUES
-- (1,'product_images/thisisengineering--GoKFTYnRoQ-unsplash.jpg',1),
-- (2,'product_images/thisisengineering-HDPbafemBI4-unsplash.jpg',2),
-- (3,'product_images/uriel-soberanes-MxVkWPiJALs-unsplash.jpg',3),
-- (4,'product_images/wesson-wang-y0_vFxOHayg-unsplash_YDcDCpw.jpg',3),
-- (5,'product_images/thisisengineering-zBLtU0zbJcU-unsplash.jpg',2);

-- -- Store order table
-- CREATE TABLE store_order (
--     id SERIAL PRIMARY KEY,
--     created_at TIMESTAMP NOT NULL,
--     status VARCHAR(10) NOT NULL,
--     transaction_id BIGINT NULL UNIQUE,
--     user_id BIGINT NOT NULL
-- );



-- -- Store order item table
-- CREATE TABLE store_orderitem (
--     id SERIAL PRIMARY KEY,
--     quantity INTEGER NOT NULL CHECK (quantity >= 0),
--     order_id BIGINT NOT NULL,
--     product_id BIGINT NOT NULL
-- );



-- -- Store cart table
-- CREATE TABLE store_cart (
--     id SERIAL PRIMARY KEY,
--     quantity INTEGER NOT NULL CHECK (quantity >= 0),
--     reserved_until TIMESTAMP NULL,
--     product_id BIGINT NOT NULL,
--     user_id BIGINT NOT NULL
-- );

-- -- Bot knowledgebase table
-- CREATE TABLE bot_knowledgebase (
--     id SERIAL PRIMARY KEY,
--     question TEXT NOT NULL,
--     answer TEXT NOT NULL,
--     embedding TEXT NULL
-- );

-- Insert ALL 138 knowledgebase records
INSERT INTO bot_knowledgebase (id, question, answer, embedding) VALUES
(1,'hi','Hello! How can I help you today?',NULL),
(2,'hello','Hi there! What can I do for you?',NULL),
(3,'hey','Hey! How''s it going?',NULL),
(4,'good morning','Good morning! How are you today?',NULL),
(5,'good afternoon','Good afternoon! How can I assist you?',NULL),
(6,'good evening','Good evening! Need any help?',NULL),
(7,'howdy','Howdy! What can I help you with?',NULL),
(8,'hiya','Hiya! How can I help you today?',NULL),
(9,'greetings','Greetings! What brings you here today?',NULL),
(10,'sup','Hey! What''s up?',NULL),
(11,'hi','Hello! Welcome to subWay. How can I assist you today?',NULL),
(12,'hello','Hi there! Looking for something special today?',NULL),
(13,'hey','Hey! How can I help you find the perfect product?',NULL),
(14,'good morning','Good morning! Ready to shop today?',NULL),
(15,'good afternoon','Good afternoon! How can I assist with your orders?',NULL),
(16,'good evening','Good evening! Need help with your purchases?',NULL),
(17,'What products do you sell?','We sell a variety of products including clothing, electronics, accessories, and more.',NULL),
(18,'Do you have discounts?','Yes! Check our ''Offers'' section or subscribe to our newsletter for updates.',NULL),
(19,'How do I search for a product?','Use the search bar at the top of the page to find products by name or category.',NULL),
(20,'Can I filter products?','Yes! You can filter products by category, price, or rating on the category pages.',NULL),
(21,'Are products in stock?','Stock availability is shown on the product page. If out of stock, you can set a notification.',NULL),
(22,'How do I place an order?','Select your product, add it to the cart, and proceed to checkout.',NULL),
(23,'Can I cancel my order?','Yes, you can cancel orders that have not been shipped from your ''My Orders'' page.',NULL),
(24,'How do I track my order?','Go to ''My Orders'', select the order, and click ''Track Order'' for the latest updates.',NULL),
(25,'Can I change my order?','Orders can only be modified before shipping. Please contact support if needed.',NULL),
(26,'What payment methods do you accept?','We accept credit/debit cards, mobile money, PayPal, and other online payment methods.',NULL),
(27,'Do you ship internationally?','Currently, we ship within [Country]. International shipping may be available in the future.',NULL),
(28,'What are the shipping charges?','Shipping charges depend on your location and order size. It will be calculated at checkout.',NULL),
(29,'How long does delivery take?','Delivery usually takes 2-5 business days depending on your location.',NULL),
(30,'Can I change my delivery address?','You can update your delivery address before the order is shipped.',NULL),
(31,'How do I return a product?','Go to ''My Orders'', select the order, and click ''Request Return''. Follow the instructions.',NULL),
(32,'What is your refund policy?','Refunds are processed within 5-7 business days after we receive your returned item.',NULL),
(33,'Can I exchange a product?','Yes, exchanges are possible for items in perfect condition. Contact support for assistance.',NULL),
(34,'How do I create an account?','Click on ''Sign Up'' and fill out your details to create an account.',NULL),
(35,'I forgot my password, what do I do?','Click ''Forgot Password'' on the login page and follow the instructions to reset it.',NULL),
(36,'How do I contact support?','You can chat with us here, or email support@subway.com for assistance.',NULL),
(37,'Can I update my profile information?','Yes, go to ''My Account'' and update your profile details.',NULL),
(38,'howdy','Howdy! How can I help you today?',NULL),
(39,'hiya','Hiya! How can I assist you?',NULL),
(40,'What products do you sell?','We sell clothing, electronics, accessories, and more.',NULL),
(41,'Do you have discounts?','Yes! Check our ''Offers'' section or subscribe to our newsletter.',NULL),
(42,'How do I search for a product?','Use the search bar at the top of the page.',NULL),
(43,'Can I filter products?','Yes! You can filter products by category, price, or rating.',NULL),
(44,'Are products in stock?','Stock availability is shown on each product page.',NULL),
(45,'Do you restock sold-out items?','Yes, restock info is available on the product page.',NULL),
(46,'What sizes are available?','Product sizes are listed on the product page.',NULL),
(47,'Do you have product specifications?','Yes, check the details section on the product page.',NULL),
(48,'Can I compare products?','You can compare products by adding them to the compare list.',NULL),
(49,'Do you offer gift cards?','Yes, digital gift cards are available for purchase.',NULL),
(50,'How do I place an order?','Select your product, add it to the cart, and checkout.',NULL),
(51,'Can I cancel my order?','Yes, orders not yet shipped can be canceled from ''My Orders''.',NULL),
(52,'How do I track my order?','Go to ''My Orders'' and click ''Track Order''.',NULL),
(53,'Can I change my order?','Orders can only be changed before shipping. Contact support.',NULL),
(54,'What payment methods do you accept?','We accept cards, PayPal, mobile money, and others.',NULL),
(55,'Can I pay on delivery?','Yes, cash-on-delivery is available in select locations.',NULL),
(56,'Is my payment secure?','Yes, all payments are processed securely with SSL encryption.',NULL),
(57,'Can I save my payment info?','Yes, enable ''Save Payment Method'' during checkout.',NULL),
(58,'Do you offer installment payments?','Yes, some products support installment plans.',NULL),
(59,'What is the checkout process?','Add items to cart, select shipping, provide payment, and confirm order.',NULL),
(60,'Do you ship internationally?','Currently, we ship within [Country]. International shipping coming soon.',NULL),
(61,'What are the shipping charges?','Charges depend on location and order size; calculated at checkout.',NULL),
(62,'How long does delivery take?','Delivery takes 2-5 business days depending on location.',NULL),
(63,'Can I change my delivery address?','Yes, before the order ships.',NULL),
(64,'Do you provide tracking?','Yes, tracking is available in ''My Orders''.',NULL),
(65,'Can I schedule delivery?','Yes, select ''Delivery Options'' during checkout.',NULL),
(66,'Do you deliver on weekends?','Delivery depends on your location and shipping method.',NULL),
(67,'What carriers do you use?','We use major local carriers and express delivery services.',NULL),
(68,'What happens if I''m not home?','The carrier will leave a note or attempt redelivery.',NULL),
(69,'Can I pick up from store?','Yes, select ''Store Pickup'' if available.',NULL),
(70,'How do I return a product?','Request a return from ''My Orders'' and follow instructions.',NULL),
(71,'What is your refund policy?','Refunds are processed 5-7 business days after receiving returns.',NULL),
(72,'Can I exchange a product?','Yes, for items in perfect condition. Contact support.',NULL),
(73,'Do you cover return shipping?','Return shipping may be covered depending on the reason.',NULL),
(74,'What items are non-returnable?','Certain items like digital products and clearance items cannot be returned.',NULL),
(75,'How do I track my return?','Return status is updated in ''My Orders''.',NULL),
(76,'Can I get store credit instead of refund?','Yes, choose ''Store Credit'' during return request.',NULL),
(77,'How long do exchanges take?','Exchanges are processed within 7 business days.',NULL),
(78,'Can I return a gift?','Yes, gifts can be returned with proof of purchase.',NULL),
(79,'Do you accept partial returns?','Yes, you can return individual items from a multi-item order.',NULL),
(80,'How do I create an account?','Click ''Sign Up'' and fill out your details.',NULL),
(81,'I forgot my password, what do I do?','Click ''Forgot Password'' and follow the instructions.',NULL),
(82,'How do I contact support?','Chat with us here or email support@subway.com.',NULL),
(83,'Can I update my profile?','Go to ''My Account'' and update your information.',NULL),
(84,'Can I delete my account?','Yes, contact support to delete your account.',NULL),
(85,'Can I link social accounts?','Yes, link accounts under ''Account Settings''.',NULL),
(86,'How do I change my email?','Update email under ''Account Settings''.',NULL),
(87,'How do I change my phone number?','Update phone under ''Account Settings''.',NULL),
(88,'Can I view my order history?','Yes, ''My Orders'' shows your complete history.',NULL),
(89,'How do I set notifications?','Go to ''Account Settings'' and customize notifications.',NULL),
(90,'Do you have promo codes?','Promo codes are shared via newsletter and special campaigns.',NULL),
(91,'How do I apply a coupon?','Enter the code at checkout under ''Apply Coupon''.',NULL),
(92,'Can I use multiple coupons?','Only one coupon can be applied per order.',NULL),
(93,'Do you offer seasonal discounts?','Yes, check our ''Offers'' section during holidays.',NULL),
(94,'Can I get a student discount?','Yes, provide a valid student ID at checkout.',NULL),
(95,'Do you offer first-order discounts?','Yes, new users get a discount on their first order.',NULL),
(96,'How do I check coupon validity?','Enter the code at checkout to see if it''s valid.',NULL),
(97,'Can I use expired coupons?','No, expired coupons cannot be applied.',NULL),
(98,'Do you offer referral discounts?','Yes, invite friends to get discounts.',NULL),
(99,'Are discounts stackable?','No, only one discount applies per order.',NULL),
(100,'The website is not loading','Please check your internet connection or try refreshing.',NULL),
(101,'I get an error at checkout','Try clearing your cache and reloading the page.',NULL),
(102,'Payment failed, what do I do?','Ensure card details are correct or try another payment method.',NULL),
(103,'I can''t add items to cart','Ensure the product is in stock and refresh the page.',NULL),
(104,'I can''t login','Reset your password or clear cookies and try again.',NULL),
(105,'The search is not working','Try using different keywords or refresh the page.',NULL),
(106,'Images are not loading','Check your internet connection and reload the page.',NULL),
(107,'I receive duplicate emails','Contact support to resolve email issues.',NULL),
(108,'I cannot apply coupon','Ensure it is valid and not expired.',NULL),
(109,'Website is slow','Clear cache or try a different browser.',NULL),
(110,'Do you have a loyalty program?','Yes, earn points for each purchase and redeem rewards.',NULL),
(111,'How do I join the loyalty program?','Sign up and your account will automatically earn points.',NULL),
(112,'How do I check my points?','Go to ''My Account'' → ''Loyalty Points''.',NULL),
(113,'How do I redeem points?','Apply points at checkout to reduce order total.',NULL),
(114,'Do points expire?','Yes, points expire 12 months after being earned.',NULL),
(115,'Can I transfer points?','No, points are tied to your account.',NULL),
(116,'Do I earn points on discounted items?','Yes, points are calculated on final price.',NULL),
(117,'Are there tier levels in loyalty program?','Yes, Bronze, Silver, and Gold tiers with extra benefits.',NULL),
(118,'Can I lose points?','Points are lost if an order is returned or cancelled.',NULL),
(119,'Do loyalty members get exclusive offers?','Yes, members receive special discounts and early access.',NULL),
(120,'Do you offer gift wrapping?','Yes, select ''Gift Wrap'' during checkout.',NULL),
(121,'Can I schedule a future delivery?','Yes, select delivery date during checkout.',NULL),
(122,'Do you provide invoices?','Yes, invoices are emailed after purchase.',NULL),
(123,'Can I save my favorite products?','Yes, add products to ''Wishlist''.',NULL),
(124,'Can I request a specific courier?','Yes, choose preferred courier if available.',NULL),
(125,'Do you have a store locator?','Yes, use ''Store Locator'' to find nearby stores.',NULL),
(126,'Can I leave product reviews?','Yes, write reviews on the product page.',NULL),
(127,'How do I report a problem?','Contact support with details of the issue.',NULL),
(128,'Can I chat with customer support?','Yes, chat is available 24/7 via this widget.',NULL),
(129,'Do you have a mobile app?','Yes, download our app from the App Store or Google Play.',NULL),
(130,'who are you','I am AI assistance which designed to help you with any queries',NULL),
(131,'ok','Great! Let me know if there''s anything else I can help you with.',NULL),
(132,'Thank, you','Anytime! Let me know if you need anything else.',NULL),
(138,'how are you?','Fine, how''re you?',NULL);

-- Bot conversation table
-- CREATE TABLE bot_conversation (
--     id SERIAL PRIMARY KEY,
--     created_at TIMESTAMP NOT NULL,
--     client_id BIGINT NOT NULL,
--     support_id BIGINT NOT NULL,
--     CONSTRAINT unique_client_support_conversation UNIQUE (client_id, support_id)
-- );

-- -- Bot message table
-- CREATE TABLE bot_message (
--     id SERIAL PRIMARY KEY,
--     content TEXT NOT NULL,
--     timestamp TIMESTAMP NOT NULL,
--     conversation_id BIGINT NOT NULL,
--     recipient_id BIGINT NOT NULL,
--     sender_id BIGINT NOT NULL
-- );

-- -- Create indexes for better performance
-- CREATE INDEX store_product_category_id_574bae65 ON store_product (category_id);
-- CREATE INDEX store_product_created_by_id_15d9a640 ON store_product (created_by_id);
-- CREATE INDEX store_productimage_product_id_e50e4046 ON store_productimage (product_id);
-- CREATE INDEX store_orderitem_order_id_acf8722d ON store_orderitem (order_id);
-- CREATE INDEX store_orderitem_product_id_f2b098d4 ON store_orderitem (product_id);
-- CREATE INDEX store_order_user_id_ae5f7a5f ON store_order (user_id);
-- CREATE INDEX store_cart_product_id_b219c080 ON store_cart (product_id);
-- CREATE INDEX store_cart_user_id_99e99107 ON store_cart (user_id);
-- CREATE UNIQUE INDEX store_cart_user_id_product_id_3d6d7f8d_uniq ON store_cart (user_id, product_id);

-- CREATE INDEX bot_message_conversation_id_73ed007b ON bot_message (conversation_id);
-- CREATE INDEX bot_message_recipient_id_e387509b ON bot_message (recipient_id);
-- CREATE INDEX bot_message_sender_id_38bf167e ON bot_message (sender_id);
-- CREATE INDEX bot_conversation_client_id_65a43c15 ON bot_conversation (client_id);
-- CREATE INDEX bot_conversation_support_id_95fccd40 ON bot_conversation (support_id);

-- -- Reset sequences
-- SELECT setval('store_category_id_seq', (SELECT MAX(id) FROM store_category));
-- SELECT setval('store_product_id_seq', (SELECT MAX(id) FROM store_product));
-- SELECT setval('store_productimage_id_seq', (SELECT MAX(id) FROM store_productimage));
-- SELECT setval('store_order_id_seq', (SELECT MAX(id) FROM store_order));
-- SELECT setval('store_orderitem_id_seq', (SELECT MAX(id) FROM store_orderitem));
-- SELECT setval('bot_knowledgebase_id_seq', (SELECT MAX(id) FROM bot_knowledgebase));

COMMIT;
