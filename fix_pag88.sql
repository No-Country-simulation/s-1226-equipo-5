INSERT INTO financial_records (
    upload_id, financial_source, transaction_id, invoice_number,
    transaction_date, amount_original, currency_original,
    bank_reference, description, bank_name, movement_type,
    payment_status, raw_data, created_at
)
VALUES (
    5,
    'FUENTE_B',
    'PAG-00088',
    'FACT-0068',
    '2026-10-24',
    245236.93,
    'COP',
    'FACT-0068',
    'PAGO INCOMPLETO',
    'Santander',
    'ABONO',
    'PARCIAL',
    '{"id_pago":"PAG-00088","fecha_pago":"","banco":"Santander","importe_pagado":"245236.93","referencia_pago":"FACT-0068","concepto":"PAGO INCOMPLETO","tipo_movimiento":"ABONO"}',
    NOW()
);

UPDATE file_uploads
SET status = 'EXITOSO',
    processed_rows = 100,
    error_rows = 0,
    error_message = NULL
WHERE id = 5;