-- Structure MySQL seulement. Aucune donnée. Export B18.

CREATE TABLE `services` (
  `id_service` int unsigned NOT NULL AUTO_INCREMENT,
  `nom` varchar(150) COLLATE utf8mb4_unicode_ci NOT NULL,
  `description` text COLLATE utf8mb4_unicode_ci,
  `contact_email` varchar(150) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `contact_telephone` varchar(20) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_service`),
  UNIQUE KEY `nom` (`nom`)
) ENGINE=InnoDB AUTO_INCREMENT=8 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `categories` (
  `id_categorie` int unsigned NOT NULL AUTO_INCREMENT,
  `nom` varchar(150) COLLATE utf8mb4_unicode_ci NOT NULL,
  `description` text COLLATE utf8mb4_unicode_ci,
  `type` enum('doleance','projet','les_deux') COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'doleance',
  `id_service` int unsigned DEFAULT NULL,
  `actif` tinyint(1) NOT NULL DEFAULT '1',
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_categorie`),
  UNIQUE KEY `unique_nom_type` (`nom`,`type`),
  KEY `fk_categories_service` (`id_service`),
  CONSTRAINT `fk_categories_service` FOREIGN KEY (`id_service`) REFERENCES `services` (`id_service`) ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=22 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `users` (
  `id_user` int unsigned NOT NULL AUTO_INCREMENT,
  `nom` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `prenom` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `email` varchar(150) COLLATE utf8mb4_unicode_ci NOT NULL,
  `telephone` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  `mot_de_passe` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `role` enum('porteur_projet','agent','responsable','admin') COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'porteur_projet',
  `id_service` int unsigned DEFAULT NULL,
  `email_verifie_at` timestamp NULL DEFAULT NULL,
  `actif` tinyint(1) NOT NULL DEFAULT '1',
  `doit_changer_mdp` tinyint(1) NOT NULL DEFAULT '0',
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_user`),
  UNIQUE KEY `email` (`email`),
  UNIQUE KEY `telephone` (`telephone`),
  KEY `fk_users_service` (`id_service`),
  CONSTRAINT `fk_users_service` FOREIGN KEY (`id_service`) REFERENCES `services` (`id_service`) ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=14 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `verifications_kyc` (
  `id_verification` int unsigned NOT NULL AUTO_INCREMENT,
  `id_user` int unsigned NOT NULL,
  `type_piece` enum('cni','passeport','permis_conduire') COLLATE utf8mb4_unicode_ci NOT NULL,
  `numero_piece` varchar(50) COLLATE utf8mb4_unicode_ci NOT NULL,
  `piece_identite_recto` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `piece_identite_verso` varchar(255) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `statut` enum('en_attente','en_cours_verification','verifie','rejete') COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'en_attente',
  `id_user_verificateur` int unsigned DEFAULT NULL,
  `verifie_at` timestamp NULL DEFAULT NULL,
  `motif_rejet` text COLLATE utf8mb4_unicode_ci,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_verification`),
  UNIQUE KEY `id_user` (`id_user`),
  KEY `fk_verifications_verificateur` (`id_user_verificateur`),
  CONSTRAINT `fk_verifications_user` FOREIGN KEY (`id_user`) REFERENCES `users` (`id_user`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_verifications_verificateur` FOREIGN KEY (`id_user_verificateur`) REFERENCES `users` (`id_user`) ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=6 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `soumissions` (
  `id_soumission` int unsigned NOT NULL AUTO_INCREMENT,
  `reference` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  `type` enum('doleance','projet') COLLATE utf8mb4_unicode_ci NOT NULL,
  `id_user` int unsigned DEFAULT NULL,
  `contact_nom` varchar(150) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `contact_telephone` varchar(20) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `contact_email` varchar(150) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `titre` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `description` text COLLATE utf8mb4_unicode_ci NOT NULL,
  `id_categorie` int unsigned DEFAULT NULL,
  `region` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `commune` varchar(100) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `quartier` varchar(150) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `latitude` decimal(10,8) DEFAULT NULL,
  `longitude` decimal(11,8) DEFAULT NULL,
  `statut` enum('soumis','en_instruction','affecte','valide','rejete','en_cours','termine') COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'soumis',
  `id_service_affecte` int unsigned DEFAULT NULL,
  `id_agent_instructeur` int unsigned DEFAULT NULL,
  `resume_ia` text COLLATE utf8mb4_unicode_ci,
  `id_categorie_suggeree_ia` int unsigned DEFAULT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_soumission`),
  UNIQUE KEY `reference` (`reference`),
  KEY `idx_statut` (`statut`),
  KEY `idx_type` (`type`),
  KEY `idx_region` (`region`),
  KEY `idx_created_at` (`created_at`),
  KEY `fk_soumissions_user` (`id_user`),
  KEY `fk_soumissions_categorie` (`id_categorie`),
  KEY `fk_soumissions_service` (`id_service_affecte`),
  KEY `fk_soumissions_agent` (`id_agent_instructeur`),
  KEY `fk_soumissions_categorie_ia` (`id_categorie_suggeree_ia`),
  CONSTRAINT `fk_soumissions_agent` FOREIGN KEY (`id_agent_instructeur`) REFERENCES `users` (`id_user`) ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT `fk_soumissions_categorie` FOREIGN KEY (`id_categorie`) REFERENCES `categories` (`id_categorie`) ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT `fk_soumissions_categorie_ia` FOREIGN KEY (`id_categorie_suggeree_ia`) REFERENCES `categories` (`id_categorie`) ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT `fk_soumissions_service` FOREIGN KEY (`id_service_affecte`) REFERENCES `services` (`id_service`) ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT `fk_soumissions_user` FOREIGN KEY (`id_user`) REFERENCES `users` (`id_user`) ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=17 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `doleances` (
  `id_doleance` int unsigned NOT NULL AUTO_INCREMENT,
  `id_soumission` int unsigned NOT NULL,
  `urgence` enum('faible','moyenne','haute','critique') COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'moyenne',
  PRIMARY KEY (`id_doleance`),
  UNIQUE KEY `id_soumission` (`id_soumission`),
  CONSTRAINT `fk_doleances_soumission` FOREIGN KEY (`id_soumission`) REFERENCES `soumissions` (`id_soumission`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=16 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `projets` (
  `id_projet` int unsigned NOT NULL AUTO_INCREMENT,
  `id_soumission` int unsigned NOT NULL,
  `organisation_porteuse` varchar(200) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `budget_estime` decimal(12,2) DEFAULT NULL,
  `duree_mois` int unsigned DEFAULT NULL,
  `beneficiaires_estimes` int unsigned DEFAULT NULL,
  `impact_attendu` text COLLATE utf8mb4_unicode_ci,
  `plan_mise_en_oeuvre` text COLLATE utf8mb4_unicode_ci,
  PRIMARY KEY (`id_projet`),
  UNIQUE KEY `id_soumission` (`id_soumission`),
  CONSTRAINT `fk_projets_soumission` FOREIGN KEY (`id_soumission`) REFERENCES `soumissions` (`id_soumission`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=2 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `pieces_jointes` (
  `id_piece_jointe` int unsigned NOT NULL AUTO_INCREMENT,
  `id_soumission` int unsigned NOT NULL,
  `nom_fichier` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `chemin` varchar(500) COLLATE utf8mb4_unicode_ci NOT NULL,
  `type_mime` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `taille_octets` int unsigned NOT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_piece_jointe`),
  KEY `idx_soumission` (`id_soumission`),
  CONSTRAINT `fk_pieces_jointes_soumission` FOREIGN KEY (`id_soumission`) REFERENCES `soumissions` (`id_soumission`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=10 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `soutiens` (
  `id_soutien` int unsigned NOT NULL AUTO_INCREMENT,
  `id_soumission` int unsigned NOT NULL,
  `id_user` int unsigned NOT NULL,
  `date_soutien` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_soutien`),
  UNIQUE KEY `unique_soutien` (`id_soumission`,`id_user`),
  KEY `idx_soumission` (`id_soumission`),
  KEY `idx_user` (`id_user`),
  CONSTRAINT `fk_soutiens_soumission` FOREIGN KEY (`id_soumission`) REFERENCES `soumissions` (`id_soumission`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_soutiens_user` FOREIGN KEY (`id_user`) REFERENCES `users` (`id_user`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=11 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `commentaires` (
  `id_commentaire` int unsigned NOT NULL AUTO_INCREMENT,
  `id_soumission` int unsigned NOT NULL,
  `id_user` int unsigned NOT NULL,
  `contenu` text COLLATE utf8mb4_unicode_ci NOT NULL,
  `visible_public` tinyint(1) NOT NULL DEFAULT '1',
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_commentaire`),
  KEY `idx_soumission` (`id_soumission`),
  KEY `idx_user` (`id_user`),
  CONSTRAINT `fk_commentaires_soumission` FOREIGN KEY (`id_soumission`) REFERENCES `soumissions` (`id_soumission`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_commentaires_user` FOREIGN KEY (`id_user`) REFERENCES `users` (`id_user`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=6 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `historique_statuts` (
  `id_historique` int unsigned NOT NULL AUTO_INCREMENT,
  `id_soumission` int unsigned NOT NULL,
  `ancien_statut` varchar(50) COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `nouveau_statut` varchar(50) COLLATE utf8mb4_unicode_ci NOT NULL,
  `id_user_modificateur` int unsigned DEFAULT NULL,
  `commentaire` text COLLATE utf8mb4_unicode_ci,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_historique`),
  KEY `idx_soumission` (`id_soumission`),
  KEY `idx_created_at` (`created_at`),
  KEY `fk_historique_user` (`id_user_modificateur`),
  CONSTRAINT `fk_historique_soumission` FOREIGN KEY (`id_soumission`) REFERENCES `soumissions` (`id_soumission`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_historique_user` FOREIGN KEY (`id_user_modificateur`) REFERENCES `users` (`id_user`) ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=18 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `notifications` (
  `id_notification` int unsigned NOT NULL AUTO_INCREMENT,
  `id_user` int unsigned NOT NULL,
  `id_soumission` int unsigned DEFAULT NULL,
  `titre` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `message` text COLLATE utf8mb4_unicode_ci NOT NULL,
  `lu` tinyint(1) NOT NULL DEFAULT '0',
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_notification`),
  KEY `idx_user_lu` (`id_user`,`lu`),
  KEY `idx_created_at` (`created_at`),
  KEY `fk_notifications_soumission` (`id_soumission`),
  CONSTRAINT `fk_notifications_soumission` FOREIGN KEY (`id_soumission`) REFERENCES `soumissions` (`id_soumission`) ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT `fk_notifications_user` FOREIGN KEY (`id_user`) REFERENCES `users` (`id_user`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
