-- Automatically created PK/UQ/exclusion indexes are not duplicated here.
CREATE INDEX idx_salon_public_district ON beauty.salon(district_id,salon_id) WHERE publication_status='PUBLISHED';
CREATE INDEX idx_service_salon_type_price ON beauty.salon_service(salon_id,service_type_id,price) WHERE is_active;
CREATE INDEX idx_service_type_price ON beauty.salon_service(service_type_id,price,salon_id) WHERE is_active;
CREATE INDEX idx_master_salon ON beauty.master(salon_id,master_id) WHERE is_active;
CREATE INDEX idx_assignment_service ON beauty.master_service(salon_service_id,master_id) WHERE is_active;
CREATE INDEX idx_work_master_date ON beauty.work_interval(master_id,work_date,start_time);
CREATE INDEX idx_appointment_client_time ON beauty.appointment(client_user_id,start_at DESC);
CREATE INDEX idx_appointment_master_time ON beauty.appointment(master_id,start_at);
CREATE INDEX idx_appointment_service_future ON beauty.appointment(salon_service_id,start_at) WHERE status='CONFIRMED';
