ALTER TABLE consultations
    ADD COLUMN patient_age INTEGER,
    ADD COLUMN patient_weight_kg NUMERIC(5, 2),
    ADD COLUMN consultation_topic TEXT,
    ADD CONSTRAINT consultation_patient_age_range CHECK (patient_age BETWEEN 18 AND 120),
    ADD CONSTRAINT consultation_patient_weight_range CHECK (patient_weight_kg > 0 AND patient_weight_kg <= 500),
    ADD CONSTRAINT consultation_topic_length CHECK (char_length(btrim(consultation_topic)) BETWEEN 1 AND 4000);
