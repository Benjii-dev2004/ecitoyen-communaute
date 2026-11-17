<?php
/** Export de structure et indicateurs agrégés uniquement — SPEC B18, étape 0. */
declare(strict_types=1);

if (PHP_SAPI !== 'cli' || $argc !== 3) {
    fwrite(STDERR, "Usage: php audit_mysql.php <config_database.php> <output_directory>\n");
    exit(2);
}

$outputDirectory = $argv[2];
$connection = null;
try {
    $config = require $argv[1];
    $connection = new PDO(
        "mysql:host={$config['host']};port={$config['port']};dbname={$config['database']};charset={$config['charset']}",
        $config['username'],
        $config['password'],
        [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION, PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC, PDO::ATTR_TIMEOUT => 5]
    );
    $connection->exec('SET TRANSACTION READ ONLY');
    $connection->beginTransaction();
    $report = ['checked_at_utc' => gmdate('c'), 'scope' => 'schema_and_aggregates_only'];
    $report['server'] = $connection->query('SELECT VERSION() AS version, @@session.time_zone AS session_timezone, @@system_time_zone AS system_timezone')->fetch();
    $report['columns'] = $connection->query('SELECT TABLE_NAME AS table_name, COLUMN_NAME AS column_name, COLUMN_TYPE AS column_type, IS_NULLABLE AS is_nullable, COLUMN_DEFAULT AS column_default, EXTRA AS extra FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() ORDER BY TABLE_NAME, ORDINAL_POSITION')->fetchAll();
    $report['counts'] = $connection->query("SELECT 'services' AS table_name, COUNT(*) AS row_count FROM services UNION ALL SELECT 'categories', COUNT(*) FROM categories UNION ALL SELECT 'users', COUNT(*) FROM users UNION ALL SELECT 'verifications_kyc', COUNT(*) FROM verifications_kyc UNION ALL SELECT 'soumissions', COUNT(*) FROM soumissions UNION ALL SELECT 'doleances', COUNT(*) FROM doleances UNION ALL SELECT 'projets', COUNT(*) FROM projets UNION ALL SELECT 'pieces_jointes', COUNT(*) FROM pieces_jointes UNION ALL SELECT 'soutiens', COUNT(*) FROM soutiens UNION ALL SELECT 'commentaires', COUNT(*) FROM commentaires UNION ALL SELECT 'historique_statuts', COUNT(*) FROM historique_statuts UNION ALL SELECT 'notifications', COUNT(*) FROM notifications")->fetchAll();
    $report['foreign_keys'] = $connection->query('SELECT TABLE_NAME AS table_name, COLUMN_NAME AS column_name, REFERENCED_TABLE_NAME AS target_table, REFERENCED_COLUMN_NAME AS target_column FROM information_schema.KEY_COLUMN_USAGE WHERE TABLE_SCHEMA = DATABASE() AND REFERENCED_TABLE_NAME IS NOT NULL ORDER BY TABLE_NAME, COLUMN_NAME')->fetchAll();
    $report['submission_statuses'] = $connection->query('SELECT type, statut AS status, COUNT(*) AS row_count FROM soumissions GROUP BY type, statut ORDER BY type, statut')->fetchAll();
    $report['user_roles'] = $connection->query('SELECT role, actif AS active, COUNT(*) AS row_count FROM users GROUP BY role, actif ORDER BY role, actif')->fetchAll();
    $report['submission_quality'] = $connection->query("SELECT COUNT(*) AS total, SUM(id_user IS NULL) AS without_author, SUM(latitude IS NULL OR longitude IS NULL) AS without_coordinates, SUM(latitude NOT BETWEEN -90 AND 90 OR longitude NOT BETWEEN -180 AND 180) AS invalid_coordinates, SUM(commune IS NULL OR TRIM(commune) = '') AS without_commune, SUM(quartier IS NULL OR TRIM(quartier) = '') AS without_quartier, SUM(CHAR_LENGTH(titre) > 140) AS titles_over_140, SUM(type = 'doleance' AND CHAR_LENGTH(description) > 280) AS reports_description_over_280 FROM soumissions")->fetch();
    $report['submissions_without_attachment'] = (int) $connection->query('SELECT COUNT(*) FROM soumissions s LEFT JOIN pieces_jointes p ON p.id_soumission = s.id_soumission WHERE p.id_piece_jointe IS NULL')->fetchColumn();
    $report['project_quality'] = $connection->query('SELECT COUNT(*) AS total, SUM(budget_estime IS NULL OR budget_estime <= 0) AS without_positive_budget, SUM(budget_estime <> FLOOR(budget_estime)) AS non_integer_budget FROM projets')->fetch();
    $report['names_over_120'] = (int) $connection->query("SELECT COUNT(*) FROM users WHERE CHAR_LENGTH(TRIM(CONCAT(prenom, ' ', nom))) > 120")->fetchColumn();
    $report['orphans'] = $connection->query("SELECT 'soumissions.users' AS relation_name, COUNT(*) AS row_count FROM soumissions s LEFT JOIN users u ON u.id_user = s.id_user WHERE s.id_user IS NOT NULL AND u.id_user IS NULL UNION ALL SELECT 'doleances.soumissions', COUNT(*) FROM doleances d LEFT JOIN soumissions s ON s.id_soumission = d.id_soumission WHERE s.id_soumission IS NULL UNION ALL SELECT 'projets.soumissions', COUNT(*) FROM projets p LEFT JOIN soumissions s ON s.id_soumission = p.id_soumission WHERE s.id_soumission IS NULL UNION ALL SELECT 'pieces_jointes.soumissions', COUNT(*) FROM pieces_jointes p LEFT JOIN soumissions s ON s.id_soumission = p.id_soumission WHERE s.id_soumission IS NULL")->fetchAll();

    $phones = [];
    $phoneQuality = ['total' => 0, 'plausible_format' => 0, 'invalid_format' => 0, 'normalization_collisions' => 0];
    foreach ($connection->query('SELECT telephone FROM users')->fetchAll(PDO::FETCH_COLUMN) as $phone) {
        ++$phoneQuality['total'];
        $normalized = preg_replace('/[\s().-]+/', '', trim($phone));
        if (str_starts_with($normalized, '00')) { $normalized = '+' . substr($normalized, 2); }
        if (preg_match('/^[0-9]{8}$/D', $normalized)) { $normalized = '+227' . $normalized; }
        if (!preg_match('/^\+[1-9][0-9]{7,14}$/D', $normalized)) { ++$phoneQuality['invalid_format']; continue; }
        ++$phoneQuality['plausible_format'];
        if (isset($phones[$normalized])) { ++$phoneQuality['normalization_collisions']; }
        $phones[$normalized] = true;
    }
    unset($phones, $phone, $normalized);
    $report['phone_syntax_screening'] = $phoneQuality;
    $report['phone_screening_limit'] = 'Syntactic screening only; phonenumbers validation and OTP ownership verification remain required.';

    $ddlQueries = [
        'services' => 'SHOW CREATE TABLE services',
        'categories' => 'SHOW CREATE TABLE categories',
        'users' => 'SHOW CREATE TABLE users',
        'verifications_kyc' => 'SHOW CREATE TABLE verifications_kyc',
        'soumissions' => 'SHOW CREATE TABLE soumissions',
        'doleances' => 'SHOW CREATE TABLE doleances',
        'projets' => 'SHOW CREATE TABLE projets',
        'pieces_jointes' => 'SHOW CREATE TABLE pieces_jointes',
        'soutiens' => 'SHOW CREATE TABLE soutiens',
        'commentaires' => 'SHOW CREATE TABLE commentaires',
        'historique_statuts' => 'SHOW CREATE TABLE historique_statuts',
        'notifications' => 'SHOW CREATE TABLE notifications',
    ];
    $ddl = "-- Structure MySQL seulement. Aucune donnée. Export B18.\n";
    foreach ($ddlQueries as $query) {
        $row = $connection->query($query)->fetch(PDO::FETCH_NUM);
        $ddl .= "\n" . $row[1] . ";\n";
    }
    $connection->rollBack();
    if (!is_dir($outputDirectory) && !mkdir($outputDirectory, 0755, true)) {
        throw new RuntimeException('Output directory unavailable.');
    }
    $json = json_encode($report, JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE | JSON_THROW_ON_ERROR) . "\n";
    foreach (['mysql-audit.json' => $json, 'mysql-schema.sql' => $ddl] as $name => $content) {
        $path = $outputDirectory . DIRECTORY_SEPARATOR . $name;
        $file = fopen($path, 'x');
        if ($file === false) { throw new RuntimeException('Output file already exists or is inaccessible.'); }
        try {
            $written = fwrite($file, $content);
            if ($written !== strlen($content)) { throw new RuntimeException('Incomplete export.'); }
        } finally { fclose($file); }
    }
    echo json_encode(['status' => 'ok', 'tables' => count($report['counts']), 'columns' => count($report['columns']), 'counts' => $report['counts'], 'submission_quality' => $report['submission_quality'], 'submissions_without_attachment' => $report['submissions_without_attachment'], 'phone_quality' => $phoneQuality, 'project_quality' => $report['project_quality'], 'server' => $report['server']], JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE), "\n";
} catch (Throwable $error) {
    if ($connection instanceof PDO && $connection->inTransaction()) { $connection->rollBack(); }
    fwrite(STDERR, 'Audit indisponible ; aucun détail de connexion affiché. Code : ' . $error->getCode() . "\n");
    exit(1);
}
