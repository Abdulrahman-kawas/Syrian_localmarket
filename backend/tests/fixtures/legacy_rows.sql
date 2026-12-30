-- Rows as the original application wrote them, including its known defects
-- (two verified accounts on one phone, non-food category, a pending scan that never expired).
INSERT INTO users (id, email, phone, password_hash, role, verification_method, verification_status, verification_code, created_at) VALUES
 ('00000000-0000-4000-8000-000000000001','seller@example.com','+963944000001','x','seller','email','verified',NULL,'2026-07-20'),
 ('00000000-0000-4000-8000-000000000002','buyer@example.com','0944 000 002','x','consumer','email','verified',NULL,'2026-07-21'),
 ('00000000-0000-4000-8000-000000000003','dup@example.com','+963944000001','x','consumer','email','verified',NULL,'2026-08-01'),
 ('00000000-0000-4000-8000-000000000004','pending@example.com','+963944000004','x','consumer','email','pending','123456','2026-08-02'),
 ('00000000-0000-4000-8000-000000000005','admin@example.com','+963944000005','x','admin','email','verified',NULL,'2026-07-19');
INSERT INTO categories (id, name_ar, name_en, slug) VALUES
 ('00000000-0000-4000-8000-0000000000c1','مخبوزات','Bakery','bakery'),
 ('00000000-0000-4000-8000-0000000000c2','إلكترونيات','Electronics','electronics');
INSERT INTO sellers (id, user_id, type, category_id, shop_name, geo_point, location_description) VALUES
 ('00000000-0000-4000-8000-0000000000a1','00000000-0000-4000-8000-000000000001','shop','00000000-0000-4000-8000-0000000000c1','فرن الحي', ST_SetSRID(ST_MakePoint(36.2765,33.5138),4326),'جنب الجامع');
INSERT INTO products (id, seller_id, type, title, original_price, discounted_price, quantity, status, expiry_date, expiry_class) VALUES
 ('00000000-0000-4000-8000-0000000000b1','00000000-0000-4000-8000-0000000000a1','near_expiry','خبز',100,50,7,'active',NULL,NULL),
 ('00000000-0000-4000-8000-0000000000b2','00000000-0000-4000-8000-0000000000a1','regular','كعك',80,80,0,'sold_out','2026-08-10','best_before');
INSERT INTO product_qr (id, product_id, code) VALUES
 ('00000000-0000-4000-8000-0000000000e1','00000000-0000-4000-8000-0000000000b1','legacy-code');
INSERT INTO price_history (id, product_id, original_price, discounted_price, changed_by) VALUES
 ('00000000-0000-4000-8000-0000000000f1','00000000-0000-4000-8000-0000000000b1',100,50,'00000000-0000-4000-8000-000000000001');
INSERT INTO transactions (id, product_id, seller_id, consumer_id, quantity, status, scanned_at, confirmed_at) VALUES
 ('00000000-0000-4000-8000-0000000000d1','00000000-0000-4000-8000-0000000000b1','00000000-0000-4000-8000-0000000000a1','00000000-0000-4000-8000-000000000002',3,'confirmed','2026-08-05 10:00+00','2026-08-05 10:05+00'),
 ('00000000-0000-4000-8000-0000000000d2','00000000-0000-4000-8000-0000000000b1','00000000-0000-4000-8000-0000000000a1','00000000-0000-4000-8000-000000000003',1,'pending','2026-08-06 10:00+00',NULL);
INSERT INTO conversations (id, participant1_id, participant2_id) VALUES
 ('00000000-0000-4000-8000-000000000071','00000000-0000-4000-8000-000000000001','00000000-0000-4000-8000-000000000002');
INSERT INTO messages (id, conversation_id, sender_id, content) VALUES
 ('00000000-0000-4000-8000-000000000081','00000000-0000-4000-8000-000000000071','00000000-0000-4000-8000-000000000002','بعدو موجود؟');
INSERT INTO reviews (id, author_id, target_id, target_type, rating, status) VALUES
 ('00000000-0000-4000-8000-000000000091','00000000-0000-4000-8000-000000000002','00000000-0000-4000-8000-000000000001','seller',5,'active');
INSERT INTO complaints (id, reporter_id, target_id, target_type, listing_id, reason, status) VALUES
 ('00000000-0000-4000-8000-0000000000a9','00000000-0000-4000-8000-000000000002','00000000-0000-4000-8000-0000000000b1','listing','00000000-0000-4000-8000-0000000000b1','ريحتو غريبة','pending');
