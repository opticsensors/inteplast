-- Run with psql on a catalogue whose pieces already point to the prepared folders.
-- The former Clips feature becomes type A. Existing feature asset URLs keep their IDs.
\set ON_ERROR_STOP on
BEGIN;
LOCK TABLE feature, featurepartlink, featureasset, featurenote, featurecharacteristiclink,
           pendingcharacteristic, part, partfile IN SHARE ROW EXCLUSIVE MODE;

DO $$
DECLARE
    original feature%ROWTYPE;
    note featurenote%ROWTYPE;
    type_b uuid := '8952b810-fbc5-5be5-8aa8-e076c607231b';
    note_code text;
    note_group text;
    common_warning constant text := 'Medir los clips con la pieza montada';
BEGIN
    SELECT * INTO STRICT original FROM feature
    WHERE name IN ('Clips en Piezas', 'Clips en pieza A');
    IF original.name = 'Clips en pieza A' THEN
        IF (SELECT count(*) FROM feature WHERE name = 'Clips en pieza B') <> 1 THEN
            RAISE EXCEPTION 'Falta la ficha de Clips en pieza B.';
        END IF;
        IF EXISTS (
            SELECT 1 FROM feature f JOIN featurepartlink l ON l.feature_id = f.id
            JOIN part p ON p.id = l.part_id WHERE f.name IN ('Clips en pieza A', 'Clips en pieza B')
            AND p.folder_path IS DISTINCT FROM f.name || '/' || p.code
        ) THEN
            RAISE EXCEPTION 'Los grupos existentes de Clips difieren de las carpetas preparadas.';
        END IF;
        RETURN;
    END IF;

    CREATE TEMP TABLE clip_members ON COMMIT DROP AS
        SELECT p.id, p.code, split_part(p.folder_path, '/', 1) AS feature_name
        FROM featurepartlink l JOIN part p ON p.id = l.part_id
        WHERE l.feature_id = original.id AND p.folder_path IN
              ('Clips en pieza A/' || p.code, 'Clips en pieza B/' || p.code);
    IF (SELECT count(DISTINCT feature_name) FROM clip_members) <> 2
       OR (SELECT count(*) FROM clip_members) <>
          (SELECT count(*) FROM featurepartlink WHERE feature_id = original.id)
       OR EXISTS (SELECT 1 FROM feature WHERE name = 'Clips en pieza B')
       OR EXISTS (SELECT 1 FROM featureasset a WHERE a.feature_id = original.id AND
                  NOT EXISTS (SELECT 1 FROM clip_members m WHERE m.id = a.part_id))
       OR EXISTS (SELECT 1 FROM featurecharacteristiclink l JOIN partcharacteristic c
                  ON c.id = l.characteristic_id WHERE l.feature_id = original.id AND
                  NOT EXISTS (SELECT 1 FROM clip_members m WHERE m.id = c.part_id))
       OR EXISTS (SELECT 1 FROM pendingcharacteristic WHERE feature_id = original.id)
       OR EXISTS (SELECT 1 FROM json_array_elements_text(original.part_order) o(id)
                  WHERE NOT EXISTS (SELECT 1 FROM clip_members m WHERE m.id = o.id::uuid))
       OR original.image_id IS NOT NULL OR original.cover_3d IS NOT NULL THEN
        RAISE EXCEPTION 'La ficha o sus asociaciones no corresponden al catálogo preparado.';
    END IF;

    INSERT INTO feature (id, name, description, owner_id, created_at, part_order)
    VALUES (type_b, 'Clips en pieza B', original.description, original.owner_id, original.created_at,
        (SELECT coalesce(json_agg(o.id ORDER BY o.pos), '[]'::json)
         FROM json_array_elements_text(original.part_order) WITH ORDINALITY o(id,pos)
         JOIN clip_members m ON m.id = o.id::uuid WHERE m.feature_name = 'Clips en pieza B'));
    UPDATE feature SET name = 'Clips en pieza A', part_order =
        (SELECT coalesce(json_agg(o.id ORDER BY o.pos), '[]'::json)
         FROM json_array_elements_text(original.part_order) WITH ORDINALITY o(id,pos)
         JOIN clip_members m ON m.id = o.id::uuid WHERE m.feature_name = 'Clips en pieza A')
    WHERE id = original.id;
    UPDATE featurepartlink l SET feature_id = type_b FROM clip_members m
    WHERE l.feature_id = original.id AND l.part_id = m.id AND m.feature_name = 'Clips en pieza B';
    UPDATE featureasset a SET feature_id = type_b FROM clip_members m
    WHERE a.feature_id = original.id AND a.part_id = m.id AND m.feature_name = 'Clips en pieza B';
    UPDATE featurecharacteristiclink l SET feature_id = type_b
    FROM partcharacteristic c JOIN clip_members m ON m.id = c.part_id
    WHERE l.feature_id = original.id AND c.id = l.characteristic_id AND m.feature_name = 'Clips en pieza B';

    FOR note IN SELECT * FROM featurenote WHERE feature_id = original.id LOOP
        note_code := substring(note.title FROM '^([0-9]+)[[:space:]]*[·:–-]');
        IF note_code IS NOT NULL THEN
            SELECT feature_name INTO STRICT note_group FROM clip_members WHERE code = note_code;
            IF note_group = 'Clips en pieza B' THEN
                UPDATE featurenote SET feature_id = type_b WHERE id = note.id;
            END IF;
        ELSIF note.title = common_warning AND note.body LIKE '%H-301%' THEN
            INSERT INTO featurenote (id, feature_id, kind, title, body, position, created_at)
            VALUES (gen_random_uuid(), type_b, note.kind, note.title, note.body, note.position, note.created_at);
        ELSE
            RAISE EXCEPTION 'No se identifica el alcance de la nota %', note.title;
        END IF;
    END LOOP;
END $$;

-- Retain old feature URLs. The file slot can be empty until a drawing is released.
WITH published AS (
    SELECT l.part_id, l.feature_id, pf.file_id, s.filename
    FROM featurepartlink l LEFT JOIN partfile pf ON pf.part_id = l.part_id
         AND pf.kind = 'drawing' AND pf."primary"
    LEFT JOIN storedfile s ON s.id = pf.file_id
)
UPDATE featureasset a SET file_id = d.file_id, name = coalesce(d.filename, 'Plano')
FROM published d, part p
WHERE a.part_id = p.id AND a.part_id = d.part_id AND a.feature_id = d.feature_id
  AND p.folder_path = split_part(p.folder_path, '/', 1) || '/' || p.code
  AND a.kind = 'drawing' AND a.file_id IS DISTINCT FROM d.file_id
  AND ((a.file_id IS NULL AND a.name = 'Plano') OR EXISTS
      (SELECT 1 FROM storedfile s WHERE s.id = a.file_id AND s.source = 'local'
       AND starts_with(s.source_path, p.folder_path || '/')));

INSERT INTO featureasset (id, feature_id, part_id, kind, file_id, name, position, created_at)
SELECT gen_random_uuid(), l.feature_id, l.part_id, 'drawing', s.id, s.filename,
       coalesce((SELECT max(a.position) + 1 FROM featureasset a
                 WHERE a.feature_id = l.feature_id AND a.part_id = l.part_id), 0), now()
FROM featurepartlink l JOIN partfile pf ON pf.part_id = l.part_id AND pf.kind = 'drawing' AND pf."primary"
JOIN storedfile s ON s.id = pf.file_id
JOIN part p ON p.id = l.part_id
WHERE p.folder_path = split_part(p.folder_path, '/', 1) || '/' || p.code
  AND NOT EXISTS (SELECT 1 FROM featureasset a WHERE a.feature_id = l.feature_id
                  AND a.part_id = l.part_id AND a.kind = 'drawing');

UPDATE featureasset a SET file_id = NULL, name = 'Moldflow'
FROM storedfile s, part p WHERE a.file_id = s.id AND a.part_id = p.id AND a.kind = 'moldflow'
  AND p.folder_path = split_part(p.folder_path, '/', 1) || '/' || p.code
  AND s.source = 'local' AND starts_with(s.source_path, p.folder_path || '/')
  AND lower(s.filename) LIKE '%.mfr';
COMMIT;
