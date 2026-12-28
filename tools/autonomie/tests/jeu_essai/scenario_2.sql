-- Base FICTIVE produite dans Home Assistant simulé : aucune donnée de l'installation.
BEGIN TRANSACTION;
CREATE TABLE event_data (
	data_id INTEGER NOT NULL, 
	hash BIGINT, 
	shared_data TEXT, 
	PRIMARY KEY (data_id)
);
INSERT INTO "event_data" VALUES(259,2841485438,'{"domain":"input_boolean","service":"turn_on","service_data":{"entity_id":"input_boolean.systeme_stable"}}');
INSERT INTO "event_data" VALUES(260,3621196007,'{"domain":"script","service":"resilience_integration_recover","service_data":{"op":"reprise","appelant":"automation.systeme_relance_netatmo","kind":"reload_entry","domaine_attendu":"netatmo","notify_title_prefix":"Netatmo","age_entity":"sensor.netatmo_age_donnees","unavail_entity":"binary_sensor.indisponibilite_franche_netatmo","wan_entity":"binary_sensor.contexte_wan_indisponible","seuil_minutes":70,"ok_minutes":10,"attempts_entity":"input_number.netatmo_reload_tentatives","backoff_timer":"timer.netatmo_reload_backoff","reload_target":"group.netatmo_capteurs","backoff_minutes_cap":60,"wait_timeout":"00:03:00"}}');
INSERT INTO "event_data" VALUES(261,2685871004,'{"domain":"script","service":"resilience_integration_recover","service_data":{"op":"reprise","appelant":"automation.systeme_relance_switchbot_ble","kind":"reload_entry","domaine_attendu":"switchbot","notify_title_prefix":"SwitchBot BLE","age_entity":"sensor.switchbot_ble_age_donnees","unavail_entity":"binary_sensor.indisponibilite_franche_switchbot_ble","axe_fraicheur":false,"ok_minutes":10,"attempts_entity":"input_number.switchbot_ble_reload_tentatives","backoff_timer":"timer.switchbot_ble_reload_backoff","reload_target":"group.switchbot_ble_capteurs","backoff_minutes_cap":60,"wait_timeout":"00:03:00"}}');
INSERT INTO "event_data" VALUES(262,2286538340,'{"domain":"timer","service":"cancel","service_data":{"entity_id":["timer.zigbee2mqtt_reload_backoff"]}}');
INSERT INTO "event_data" VALUES(263,4100672769,'{"domain":"input_number","service":"set_value","service_data":{"value":1,"entity_id":["input_number.zigbee_reload_tentatives"]}}');
INSERT INTO "event_data" VALUES(264,2628207992,'{"domain":"hassio","service":"addon_restart","service_data":{"addon":"45df7312_zigbee2mqtt"}}');
INSERT INTO "event_data" VALUES(265,3037006195,'{"domain":"timer","service":"start","service_data":{"duration":"00:10:00","entity_id":["timer.zigbee2mqtt_reload_backoff"]}}');
INSERT INTO "event_data" VALUES(266,3391204431,'{"domain":"script","service":"notification_envoyer","service_data":{"cible":"input_text.destinataire_factice","titre":"🚨 Zigbee2MQTT hors-ligne","message":"27/12 23:36 Tentative n°1 échouée (timeout). Prochaine relance autorisée dans 10 min."}}');
INSERT INTO "event_data" VALUES(267,1400382092,'{"domain":"input_number","service":"set_value","service_data":{"value":2,"entity_id":["input_number.zigbee_reload_tentatives"]}}');
INSERT INTO "event_data" VALUES(268,4062301886,'{"domain":"timer","service":"start","service_data":{"duration":"00:20:00","entity_id":["timer.zigbee2mqtt_reload_backoff"]}}');
INSERT INTO "event_data" VALUES(269,735717259,'{"domain":"script","service":"notification_envoyer","service_data":{"cible":"input_text.destinataire_factice","titre":"🚨 Zigbee2MQTT hors-ligne","message":"27/12 23:49 Tentative n°2 échouée (timeout). Prochaine relance autorisée dans 20 min."}}');
INSERT INTO "event_data" VALUES(270,769951667,'{"domain":"input_number","service":"set_value","service_data":{"value":3,"entity_id":["input_number.zigbee_reload_tentatives"]}}');
INSERT INTO "event_data" VALUES(271,2188366677,'{"domain":"timer","service":"start","service_data":{"duration":"00:30:00","entity_id":["timer.zigbee2mqtt_reload_backoff"]}}');
INSERT INTO "event_data" VALUES(272,3697594759,'{"domain":"script","service":"notification_envoyer","service_data":{"cible":"input_text.destinataire_factice","titre":"🚨 Zigbee2MQTT hors-ligne","message":"28/12 00:12 Tentative n°3 échouée (timeout). Prochaine relance autorisée dans 30 min."}}');
INSERT INTO "event_data" VALUES(273,2119134414,'{"domain":"input_number","service":"set_value","service_data":{"value":4,"entity_id":["input_number.zigbee_reload_tentatives"]}}');
INSERT INTO "event_data" VALUES(274,2257181728,'{"domain":"timer","service":"start","service_data":{"duration":"00:40:00","entity_id":["timer.zigbee2mqtt_reload_backoff"]}}');
INSERT INTO "event_data" VALUES(275,619005125,'{"domain":"script","service":"notification_envoyer","service_data":{"cible":"input_text.destinataire_factice","titre":"🚨 Zigbee2MQTT hors-ligne","message":"28/12 00:45 Tentative n°4 échouée (timeout). Prochaine relance autorisée dans 40 min."}}');
INSERT INTO "event_data" VALUES(276,3228514013,'{"domain":"input_number","service":"set_value","service_data":{"value":5,"entity_id":["input_number.zigbee_reload_tentatives"]}}');
INSERT INTO "event_data" VALUES(277,1772643975,'{"domain":"timer","service":"start","service_data":{"duration":"00:50:00","entity_id":["timer.zigbee2mqtt_reload_backoff"]}}');
INSERT INTO "event_data" VALUES(278,1148924963,'{"domain":"script","service":"notification_envoyer","service_data":{"cible":"input_text.destinataire_factice","titre":"🚨 Zigbee2MQTT hors-ligne","message":"28/12 01:28 Tentative n°5 échouée (timeout). Prochaine relance autorisée dans 50 min."}}');
INSERT INTO "event_data" VALUES(279,891992441,'{"domain":"script","service":"notification_envoyer","service_data":{"cible":"input_text.destinataire_factice","titre":"⛔ Zigbee2MQTT — blocage sécurité","message":"28/12 02:18 5 tentatives consécutives échouées. Arrêt des relances automatiques."}}');
INSERT INTO "event_data" VALUES(280,21060370,'{"domain":"input_number","service":"set_value","service_data":{"value":0,"entity_id":["input_number.zigbee_reload_tentatives"]}}');
INSERT INTO "event_data" VALUES(281,2351071227,'{"domain":"script","service":"resilience_integration_recover","service_data":{"op":"attempt","appelant":"automation.systeme_relance_switchbot_ble","kind":"reload_entry","domaine_attendu":"switchbot","notify_title_prefix":"SwitchBot BLE","age_entity":"sensor.switchbot_ble_age_donnees","unavail_entity":"binary_sensor.indisponibilite_franche_switchbot_ble","axe_fraicheur":false,"ok_minutes":10,"attempts_entity":"input_number.switchbot_ble_reload_tentatives","backoff_timer":"timer.switchbot_ble_reload_backoff","reload_target":"group.switchbot_ble_capteurs","backoff_minutes_cap":60,"wait_timeout":"00:03:00"}}');
INSERT INTO "event_data" VALUES(282,2663982196,'{"domain":"script","service":"resilience_integration_recover","service_data":{"op":"reset","appelant":"automation.systeme_relance_switchbot_ble","notify_title_prefix":"SwitchBot BLE","age_entity":"sensor.switchbot_ble_age_donnees","ok_minutes":10,"axe_fraicheur":false,"attempts_entity":"input_number.switchbot_ble_reload_tentatives","backoff_timer":"timer.switchbot_ble_reload_backoff","backoff_minutes_cap":60}}');
INSERT INTO "event_data" VALUES(283,4254011621,'{"domain":"input_text","service":"set_value","service_data":{"entity_id":"input_text.ecs_target_temp_session","value":"55"}}');
INSERT INTO "event_data" VALUES(284,1177217780,'{"domain":"input_boolean","service":"turn_on","service_data":{"entity_id":["input_boolean.ecs_retry_pending"]}}');
INSERT INTO "event_data" VALUES(285,2330194163,'{"domain":"input_text","service":"set_value","service_data":{"value":"a1","entity_id":["input_text.ecs_retry_attempt1_id"]}}');
INSERT INTO "event_data" VALUES(286,3568427690,'{"domain":"system_log","service":"write","service_data":{"level":"warning","message":"ECS retry arme — type=timeout_correle, attempt1_id=a1, target=55°C, commandable=on"}}');
INSERT INTO "event_data" VALUES(287,1760296155,'{"domain":"timer","service":"start","service_data":{"entity_id":["timer.ecs_retry"]}}');
INSERT INTO "event_data" VALUES(288,3735030676,'{"domain":"system_log","service":"write","service_data":{"level":"warning","message":"ECS retry declenche — tentative=2, commandable=on, target=55°C, attempt1_id=a1"}}');
INSERT INTO "event_data" VALUES(289,316946472,'{"domain":"input_boolean","service":"turn_off","service_data":{"entity_id":["input_boolean.ecs_retry_pending"]}}');
INSERT INTO "event_data" VALUES(290,3303675097,'{"domain":"input_number","service":"set_value","service_data":{"value":1,"entity_id":["input_number.ecs_retry_count"]}}');
INSERT INTO "event_data" VALUES(291,3169984290,'{"domain":"input_text","service":"set_value","service_data":{"value":"","entity_id":["input_text.ecs_retry_attempt2_id"]}}');
INSERT INTO "event_data" VALUES(292,451018499,'{"domain":"script","service":"ecs_appliquer_consigne_bridge","service_data":{"target_temp":55}}');
INSERT INTO "event_data" VALUES(293,1673539837,'{"domain":"input_text","service":"set_value","service_data":{"value":"a2","entity_id":["input_text.ecs_retry_attempt2_id"]}}');
INSERT INTO "event_data" VALUES(294,1817204085,'{"domain":"logbook","service":"log","service_data":{"name":"ECS","message":"Retry transactionnel reussi (attempt2_id=a2, attempt1_id=a1)"}}');
INSERT INTO "event_data" VALUES(295,1926756302,'{"name":"ECS","message":"Retry transactionnel reussi (attempt2_id=a2, attempt1_id=a1)","domain":"logbook"}');
INSERT INTO "event_data" VALUES(296,3492219425,'{"domain":"timer","service":"cancel","service_data":{"entity_id":["timer.ecs_retry"]}}');
INSERT INTO "event_data" VALUES(297,2598914288,'{"domain":"input_number","service":"set_value","service_data":{"value":0,"entity_id":["input_number.ecs_retry_count"]}}');
INSERT INTO "event_data" VALUES(298,1807033573,'{"domain":"input_text","service":"set_value","service_data":{"value":"","entity_id":["input_text.ecs_retry_attempt1_id"]}}');
INSERT INTO "event_data" VALUES(299,1870976656,'{"domain":"input_text","service":"set_value","service_data":{"value":"b1","entity_id":["input_text.ecs_retry_attempt1_id"]}}');
INSERT INTO "event_data" VALUES(300,210527783,'{"domain":"system_log","service":"write","service_data":{"level":"warning","message":"ECS retry arme — type=timeout_correle, attempt1_id=b1, target=55°C, commandable=on"}}');
INSERT INTO "event_data" VALUES(301,4232112077,'{"domain":"system_log","service":"write","service_data":{"level":"warning","message":"ECS retry declenche — tentative=2, commandable=on, target=55°C, attempt1_id=b1"}}');
INSERT INTO "event_data" VALUES(302,174291538,'{"domain":"input_text","service":"set_value","service_data":{"value":"b2","entity_id":["input_text.ecs_retry_attempt2_id"]}}');
INSERT INTO "event_data" VALUES(303,4233060420,'{"domain":"system_log","service":"write","service_data":{"level":"error","message":"ECS retry epuise sans applied — attempt1_id=b1, attempt2_id=b2, ack2_status=timeout"}}');
INSERT INTO "event_data" VALUES(304,1679521756,'{"domain":"script","service":"resilience_integration_recover","service_data":{"op":"attempt","appelant":"automation.systeme_relance_netatmo","kind":"reload_entry","domaine_attendu":"netatmo","notify_title_prefix":"Netatmo","age_entity":"sensor.netatmo_age_donnees","unavail_entity":"binary_sensor.indisponibilite_franche_netatmo","wan_entity":"binary_sensor.contexte_wan_indisponible","seuil_minutes":70,"ok_minutes":10,"attempts_entity":"input_number.netatmo_reload_tentatives","backoff_timer":"timer.netatmo_reload_backoff","reload_target":"group.netatmo_capteurs","backoff_minutes_cap":60,"wait_timeout":"00:03:00"}}');
INSERT INTO "event_data" VALUES(305,855315383,'{"domain":"timer","service":"start","service_data":{"duration":"00:10:00","entity_id":["timer.netatmo_reload_backoff"]}}');
INSERT INTO "event_data" VALUES(306,1389045481,'{"domain":"input_number","service":"set_value","service_data":{"value":1,"entity_id":["input_number.netatmo_reload_tentatives"]}}');
INSERT INTO "event_data" VALUES(307,1912637315,'{"domain":"homeassistant","service":"reload_config_entry","service_data":{"entry_id":"ENTREE-FACTICE-1"}}');
INSERT INTO "event_data" VALUES(308,1548025503,'{"domain":"script","service":"notification_envoyer","service_data":{"cible":"input_text.destinataire_factice","titre":"🚨 Netatmo — relance en échec","message":"28/12 13:27 Tentative n°1 échouée (retour non constaté dans le délai). Prochaine tentative après backoff (~10 min)."}}');
INSERT INTO "event_data" VALUES(309,2664722846,'{"domain":"logbook","service":"log","service_data":{"name":"Résilience intégration","message":"chaine=Netatmo op=attempt issue=echec tentative=1 entrees_resolues=1 a_recharger=1 ecartees= etats_apres=loaded"}}');
INSERT INTO "event_data" VALUES(310,1362494073,'{"name":"Résilience intégration","message":"chaine=Netatmo op=attempt issue=echec tentative=1 entrees_resolues=1 a_recharger=1 ecartees= etats_apres=loaded","domain":"logbook"}');
INSERT INTO "event_data" VALUES(311,1404159766,'{"domain":"timer","service":"start","service_data":{"duration":"00:20:00","entity_id":["timer.netatmo_reload_backoff"]}}');
INSERT INTO "event_data" VALUES(312,2390782190,'{"domain":"input_number","service":"set_value","service_data":{"value":2,"entity_id":["input_number.netatmo_reload_tentatives"]}}');
INSERT INTO "event_data" VALUES(313,640937606,'{"domain":"script","service":"notification_envoyer","service_data":{"cible":"input_text.destinataire_factice","titre":"🚨 Netatmo — relance en échec","message":"28/12 13:40 Tentative n°2 échouée (retour non constaté dans le délai). Prochaine tentative après backoff (~20 min)."}}');
INSERT INTO "event_data" VALUES(314,1058620809,'{"domain":"logbook","service":"log","service_data":{"name":"Résilience intégration","message":"chaine=Netatmo op=attempt issue=echec tentative=2 entrees_resolues=1 a_recharger=1 ecartees= etats_apres=loaded"}}');
INSERT INTO "event_data" VALUES(315,1007222538,'{"name":"Résilience intégration","message":"chaine=Netatmo op=attempt issue=echec tentative=2 entrees_resolues=1 a_recharger=1 ecartees= etats_apres=loaded","domain":"logbook"}');
INSERT INTO "event_data" VALUES(316,1046356721,'{"domain":"timer","service":"start","service_data":{"duration":"00:30:00","entity_id":["timer.netatmo_reload_backoff"]}}');
INSERT INTO "event_data" VALUES(317,1130939371,'{"domain":"input_number","service":"set_value","service_data":{"value":3,"entity_id":["input_number.netatmo_reload_tentatives"]}}');
INSERT INTO "event_data" VALUES(318,342791076,'{"domain":"script","service":"notification_envoyer","service_data":{"cible":"input_text.destinataire_factice","titre":"🚨 Netatmo — relance en échec","message":"28/12 14:03 Tentative n°3 échouée (retour non constaté dans le délai). Prochaine tentative après backoff (~30 min)."}}');
INSERT INTO "event_data" VALUES(319,3762012116,'{"domain":"logbook","service":"log","service_data":{"name":"Résilience intégration","message":"chaine=Netatmo op=attempt issue=echec tentative=3 entrees_resolues=1 a_recharger=1 ecartees= etats_apres=loaded"}}');
INSERT INTO "event_data" VALUES(320,1011620559,'{"name":"Résilience intégration","message":"chaine=Netatmo op=attempt issue=echec tentative=3 entrees_resolues=1 a_recharger=1 ecartees= etats_apres=loaded","domain":"logbook"}');
INSERT INTO "event_data" VALUES(321,3011300496,'{"domain":"timer","service":"start","service_data":{"duration":"00:40:00","entity_id":["timer.netatmo_reload_backoff"]}}');
INSERT INTO "event_data" VALUES(322,1546703328,'{"domain":"input_number","service":"set_value","service_data":{"value":4,"entity_id":["input_number.netatmo_reload_tentatives"]}}');
INSERT INTO "event_data" VALUES(323,251833444,'{"domain":"script","service":"notification_envoyer","service_data":{"cible":"input_text.destinataire_factice","titre":"🚨 Netatmo — relance en échec","message":"28/12 14:36 Tentative n°4 échouée (retour non constaté dans le délai). Prochaine tentative après backoff (~40 min)."}}');
INSERT INTO "event_data" VALUES(324,1570431927,'{"domain":"logbook","service":"log","service_data":{"name":"Résilience intégration","message":"chaine=Netatmo op=attempt issue=echec tentative=4 entrees_resolues=1 a_recharger=1 ecartees= etats_apres=loaded"}}');
INSERT INTO "event_data" VALUES(325,3946039576,'{"name":"Résilience intégration","message":"chaine=Netatmo op=attempt issue=echec tentative=4 entrees_resolues=1 a_recharger=1 ecartees= etats_apres=loaded","domain":"logbook"}');
INSERT INTO "event_data" VALUES(326,1240623099,'{"domain":"timer","service":"start","service_data":{"duration":"00:50:00","entity_id":["timer.netatmo_reload_backoff"]}}');
INSERT INTO "event_data" VALUES(327,3353031429,'{"domain":"input_number","service":"set_value","service_data":{"value":5,"entity_id":["input_number.netatmo_reload_tentatives"]}}');
INSERT INTO "event_data" VALUES(329,3328756898,'{"domain":"input_boolean","service":"turn_off","service_data":{"entity_id":"input_boolean.systeme_stable"}}');
INSERT INTO "event_data" VALUES(331,1000655778,'{"domain":"input_number","service":"set_value","service_data":{"entity_id":"input_number.netatmo_reload_tentatives","value":0}}');
CREATE TABLE event_types (
	event_type_id INTEGER NOT NULL, 
	event_type VARCHAR(64), 
	PRIMARY KEY (event_type_id)
);
INSERT INTO "event_types" VALUES(4,'call_service');
INSERT INTO "event_types" VALUES(7,'logbook_entry');
INSERT INTO "event_types" VALUES(8,'homeassistant_stop');
INSERT INTO "event_types" VALUES(10,'homeassistant_start');
CREATE TABLE events (
	event_id INTEGER NOT NULL, 
	event_type CHAR(0), 
	event_data CHAR(0), 
	origin CHAR(0), 
	origin_idx SMALLINT, 
	time_fired CHAR(0), 
	time_fired_ts FLOAT, 
	context_id CHAR(0), 
	context_user_id CHAR(0), 
	context_parent_id CHAR(0), 
	data_id INTEGER, 
	context_id_bin BLOB, 
	context_user_id_bin BLOB, 
	context_parent_id_bin BLOB, 
	event_type_id INTEGER, 
	PRIMARY KEY (event_id), 
	FOREIGN KEY(data_id) REFERENCES event_data (data_id), 
	FOREIGN KEY(event_type_id) REFERENCES event_types (event_type_id)
);
INSERT INTO "events" VALUES(261,NULL,NULL,NULL,0,NULL,1798410503.298059,NULL,NULL,NULL,259,X'01A2B99E8A35F14CC3B36682D33CD17C',NULL,NULL,4);
INSERT INTO "events" VALUES(262,NULL,NULL,NULL,0,NULL,1798410503.298059,NULL,NULL,NULL,260,X'01A2B99E8A3B83CF9A636163510285C4',NULL,X'01A2B99E8A35F14CC3B36682D33CD17C',4);
INSERT INTO "events" VALUES(263,NULL,NULL,NULL,0,NULL,1798410503.298059,NULL,NULL,NULL,261,X'01A2B99E8A68CB00E9AF6898314E837D',NULL,X'01A2B99E8A35F14CC3B36682D33CD17C',4);
INSERT INTO "events" VALUES(264,NULL,NULL,NULL,0,NULL,1798410803.308059,NULL,NULL,NULL,262,X'01A2B99E8ACC06E51E48CBB58879FF8D',NULL,X'01A2B99E8482217355A6EA91CDAE330B',4);
INSERT INTO "events" VALUES(265,NULL,NULL,NULL,0,NULL,1798410803.308059,NULL,NULL,NULL,263,X'01A2B99E8ACC06E51E48CBB58879FF8D',NULL,X'01A2B99E8482217355A6EA91CDAE330B',4);
INSERT INTO "events" VALUES(266,NULL,NULL,NULL,0,NULL,1798410803.308059,NULL,NULL,NULL,264,X'01A2B99E8ACC06E51E48CBB58879FF8D',NULL,X'01A2B99E8482217355A6EA91CDAE330B',4);
INSERT INTO "events" VALUES(267,NULL,NULL,NULL,0,NULL,1798410983.318059,NULL,NULL,NULL,265,X'01A2B99E8ACC06E51E48CBB58879FF8D',NULL,X'01A2B99E8482217355A6EA91CDAE330B',4);
INSERT INTO "events" VALUES(268,NULL,NULL,NULL,0,NULL,1798410983.318059,NULL,NULL,NULL,266,X'01A2B99E8ACC06E51E48CBB58879FF8D',NULL,X'01A2B99E8482217355A6EA91CDAE330B',4);
INSERT INTO "events" VALUES(269,NULL,NULL,NULL,0,NULL,1798411583.01,NULL,NULL,NULL,267,X'01A2B99E8B135F8886EEEA9E29747B76',NULL,X'01A2B9AEFE22EEB931637F67295C3CB2',4);
INSERT INTO "events" VALUES(270,NULL,NULL,NULL,0,NULL,1798411583.01,NULL,NULL,NULL,264,X'01A2B99E8B135F8886EEEA9E29747B76',NULL,X'01A2B9AEFE22EEB931637F67295C3CB2',4);
INSERT INTO "events" VALUES(271,NULL,NULL,NULL,0,NULL,1798411763.01,NULL,NULL,NULL,268,X'01A2B99E8B135F8886EEEA9E29747B76',NULL,X'01A2B9AEFE22EEB931637F67295C3CB2',4);
INSERT INTO "events" VALUES(272,NULL,NULL,NULL,0,NULL,1798411763.01,NULL,NULL,NULL,269,X'01A2B99E8B135F8886EEEA9E29747B76',NULL,X'01A2B9AEFE22EEB931637F67295C3CB2',4);
INSERT INTO "events" VALUES(273,NULL,NULL,NULL,0,NULL,1798412963.01,NULL,NULL,NULL,270,X'01A2B99E8B67681A5A6FE7C293C56CD4',NULL,X'01A2B9C40CC2F4BE18BED5E4081AC3E3',4);
INSERT INTO "events" VALUES(274,NULL,NULL,NULL,0,NULL,1798412963.01,NULL,NULL,NULL,264,X'01A2B99E8B67681A5A6FE7C293C56CD4',NULL,X'01A2B9C40CC2F4BE18BED5E4081AC3E3',4);
INSERT INTO "events" VALUES(275,NULL,NULL,NULL,0,NULL,1798413143.02,NULL,NULL,NULL,271,X'01A2B99E8B67681A5A6FE7C293C56CD4',NULL,X'01A2B9C40CC2F4BE18BED5E4081AC3E3',4);
INSERT INTO "events" VALUES(276,NULL,NULL,NULL,0,NULL,1798413143.02,NULL,NULL,NULL,272,X'01A2B99E8B67681A5A6FE7C293C56CD4',NULL,X'01A2B9C40CC2F4BE18BED5E4081AC3E3',4);
INSERT INTO "events" VALUES(277,NULL,NULL,NULL,0,NULL,1798414943.01,NULL,NULL,NULL,273,X'01A2B99E8BFAA050E6248B491011679A',NULL,X'01A2B9E243226D843FB4E7068C2BC88D',4);
INSERT INTO "events" VALUES(278,NULL,NULL,NULL,0,NULL,1798414943.01,NULL,NULL,NULL,264,X'01A2B99E8BFAA050E6248B491011679A',NULL,X'01A2B9E243226D843FB4E7068C2BC88D',4);
INSERT INTO "events" VALUES(279,NULL,NULL,NULL,0,NULL,1798415123.02,NULL,NULL,NULL,274,X'01A2B99E8BFAA050E6248B491011679A',NULL,X'01A2B9E243226D843FB4E7068C2BC88D',4);
INSERT INTO "events" VALUES(280,NULL,NULL,NULL,0,NULL,1798415123.02,NULL,NULL,NULL,275,X'01A2B99E8BFAA050E6248B491011679A',NULL,X'01A2B9E243226D843FB4E7068C2BC88D',4);
INSERT INTO "events" VALUES(281,NULL,NULL,NULL,0,NULL,1798417523.01,NULL,NULL,NULL,276,X'01A2B99E8C53191173D76EF90CFD1CAE',NULL,X'01A2BA09A14251C1B7C785CE4DE12436',4);
INSERT INTO "events" VALUES(282,NULL,NULL,NULL,0,NULL,1798417523.01,NULL,NULL,NULL,264,X'01A2B99E8C53191173D76EF90CFD1CAE',NULL,X'01A2BA09A14251C1B7C785CE4DE12436',4);
INSERT INTO "events" VALUES(283,NULL,NULL,NULL,0,NULL,1798417703.01,NULL,NULL,NULL,277,X'01A2B99E8C53191173D76EF90CFD1CAE',NULL,X'01A2BA09A14251C1B7C785CE4DE12436',4);
INSERT INTO "events" VALUES(284,NULL,NULL,NULL,0,NULL,1798417703.01,NULL,NULL,NULL,278,X'01A2B99E8C53191173D76EF90CFD1CAE',NULL,X'01A2BA09A14251C1B7C785CE4DE12436',4);
INSERT INTO "events" VALUES(285,NULL,NULL,NULL,0,NULL,1798420703.01,NULL,NULL,NULL,262,X'01A2B99E8CA8F2A754BFA15F694F430F',NULL,X'01A2BA3A272229EC896267D13C4DAC64',4);
INSERT INTO "events" VALUES(286,NULL,NULL,NULL,0,NULL,1798420703.01,NULL,NULL,NULL,279,X'01A2B99E8CA8F2A754BFA15F694F430F',NULL,X'01A2BA3A272229EC896267D13C4DAC64',4);
INSERT INTO "events" VALUES(345,NULL,NULL,NULL,0,NULL,1798428623.3080721,NULL,NULL,NULL,262,X'01A2B99E8DA267FCE5AF87F25738D979',NULL,X'01A2BAB12D02DB7E747716D7FC4FA8DA',4);
INSERT INTO "events" VALUES(346,NULL,NULL,NULL,0,NULL,1798428623.3080721,NULL,NULL,NULL,280,X'01A2B99E8DA267FCE5AF87F25738D979',NULL,X'01A2BAB12D02DB7E747716D7FC4FA8DA',4);
INSERT INTO "events" VALUES(381,NULL,NULL,NULL,0,NULL,1798436063.2980781,NULL,NULL,NULL,281,X'01A2B99E8E90E7D7D897696B4CF43A40',NULL,X'01A2BB248842D3EF18ACC82C913B6B1E',4);
INSERT INTO "events" VALUES(428,NULL,NULL,NULL,0,NULL,1798448663.2980869,NULL,NULL,NULL,282,X'01A2B99E8F94DC115FDB7EE581269AD9',NULL,X'01A2BBE4CB0286C1DA59AA813A0DDF6F',4);
INSERT INTO "events" VALUES(455,NULL,NULL,NULL,0,NULL,1798455863.2980919,NULL,NULL,NULL,283,X'01A2B99E9037EAC299C35A91E36E1F82',NULL,NULL,4);
INSERT INTO "events" VALUES(456,NULL,NULL,NULL,0,NULL,1798455863.2980919,NULL,NULL,NULL,284,X'01A2B99E903C32D151C1B6C1CC7D6153',NULL,X'01A2BC52A8026342FCB6309F9EACEB0C',4);
INSERT INTO "events" VALUES(457,NULL,NULL,NULL,0,NULL,1798455863.2980919,NULL,NULL,NULL,285,X'01A2B99E903C32D151C1B6C1CC7D6153',NULL,X'01A2BC52A8026342FCB6309F9EACEB0C',4);
INSERT INTO "events" VALUES(458,NULL,NULL,NULL,0,NULL,1798455863.2980919,NULL,NULL,NULL,286,X'01A2B99E903C32D151C1B6C1CC7D6153',NULL,X'01A2BC52A8026342FCB6309F9EACEB0C',4);
INSERT INTO "events" VALUES(459,NULL,NULL,NULL,0,NULL,1798455863.2980919,NULL,NULL,NULL,287,X'01A2B99E903C32D151C1B6C1CC7D6153',NULL,X'01A2BC52A8026342FCB6309F9EACEB0C',4);
INSERT INTO "events" VALUES(460,NULL,NULL,NULL,0,NULL,1798455893.01,NULL,NULL,NULL,288,X'01A2B99E904CAD4293E336DA9D9ECF78',NULL,X'01A2BC531C12AE37A7F27C24F29BFEFD',4);
INSERT INTO "events" VALUES(461,NULL,NULL,NULL,0,NULL,1798455893.01,NULL,NULL,NULL,289,X'01A2B99E904CAD4293E336DA9D9ECF78',NULL,X'01A2BC531C12AE37A7F27C24F29BFEFD',4);
INSERT INTO "events" VALUES(462,NULL,NULL,NULL,0,NULL,1798455893.01,NULL,NULL,NULL,290,X'01A2B99E904CAD4293E336DA9D9ECF78',NULL,X'01A2BC531C12AE37A7F27C24F29BFEFD',4);
INSERT INTO "events" VALUES(463,NULL,NULL,NULL,0,NULL,1798455893.01,NULL,NULL,NULL,291,X'01A2B99E904CAD4293E336DA9D9ECF78',NULL,X'01A2BC531C12AE37A7F27C24F29BFEFD',4);
INSERT INTO "events" VALUES(464,NULL,NULL,NULL,0,NULL,1798455893.01,NULL,NULL,NULL,292,X'01A2B99E904CAD4293E336DA9D9ECF78',NULL,X'01A2BC531C12AE37A7F27C24F29BFEFD',4);
INSERT INTO "events" VALUES(469,NULL,NULL,NULL,0,NULL,1798457063.2980931,NULL,NULL,NULL,293,X'01A2B99E907777017B7F371F5E87D416',NULL,X'01A2BC64F78253AAF5B9C6A70FDC228B',4);
INSERT INTO "events" VALUES(470,NULL,NULL,NULL,0,NULL,1798457063.2980931,NULL,NULL,NULL,294,X'01A2B99E907777017B7F371F5E87D416',NULL,X'01A2BC64F78253AAF5B9C6A70FDC228B',4);
INSERT INTO "events" VALUES(471,NULL,NULL,NULL,0,NULL,1798457063.2980931,NULL,NULL,NULL,295,X'01A2B99E907777017B7F371F5E87D416',NULL,X'01A2BC64F78253AAF5B9C6A70FDC228B',7);
INSERT INTO "events" VALUES(472,NULL,NULL,NULL,0,NULL,1798457063.2980931,NULL,NULL,NULL,296,X'01A2B99E907777017B7F371F5E87D416',NULL,X'01A2BC64F78253AAF5B9C6A70FDC228B',4);
INSERT INTO "events" VALUES(473,NULL,NULL,NULL,0,NULL,1798457063.2980931,NULL,NULL,NULL,297,X'01A2B99E907777017B7F371F5E87D416',NULL,X'01A2BC64F78253AAF5B9C6A70FDC228B',4);
INSERT INTO "events" VALUES(474,NULL,NULL,NULL,0,NULL,1798457063.2980931,NULL,NULL,NULL,298,X'01A2B99E907777017B7F371F5E87D416',NULL,X'01A2BC64F78253AAF5B9C6A70FDC228B',4);
INSERT INTO "events" VALUES(479,NULL,NULL,NULL,0,NULL,1798458263.298094,NULL,NULL,NULL,284,X'01A2B99E90A6E33B822E9A1D487F91FB',NULL,X'01A2BC774702804C307E835153B5F0EE',4);
INSERT INTO "events" VALUES(480,NULL,NULL,NULL,0,NULL,1798458263.298094,NULL,NULL,NULL,299,X'01A2B99E90A6E33B822E9A1D487F91FB',NULL,X'01A2BC774702804C307E835153B5F0EE',4);
INSERT INTO "events" VALUES(481,NULL,NULL,NULL,0,NULL,1798458263.298094,NULL,NULL,NULL,300,X'01A2B99E90A6E33B822E9A1D487F91FB',NULL,X'01A2BC774702804C307E835153B5F0EE',4);
INSERT INTO "events" VALUES(482,NULL,NULL,NULL,0,NULL,1798458263.298094,NULL,NULL,NULL,287,X'01A2B99E90A6E33B822E9A1D487F91FB',NULL,X'01A2BC774702804C307E835153B5F0EE',4);
INSERT INTO "events" VALUES(483,NULL,NULL,NULL,0,NULL,1798458293.01,NULL,NULL,NULL,301,X'01A2B99E90B32549254A28448CA7F96B',NULL,X'01A2BC77BB12F91D4AF2D4D48FAADC7C',4);
INSERT INTO "events" VALUES(484,NULL,NULL,NULL,0,NULL,1798458293.01,NULL,NULL,NULL,289,X'01A2B99E90B32549254A28448CA7F96B',NULL,X'01A2BC77BB12F91D4AF2D4D48FAADC7C',4);
INSERT INTO "events" VALUES(485,NULL,NULL,NULL,0,NULL,1798458293.01,NULL,NULL,NULL,290,X'01A2B99E90B32549254A28448CA7F96B',NULL,X'01A2BC77BB12F91D4AF2D4D48FAADC7C',4);
INSERT INTO "events" VALUES(486,NULL,NULL,NULL,0,NULL,1798458293.01,NULL,NULL,NULL,291,X'01A2B99E90B32549254A28448CA7F96B',NULL,X'01A2BC77BB12F91D4AF2D4D48FAADC7C',4);
INSERT INTO "events" VALUES(487,NULL,NULL,NULL,0,NULL,1798458293.01,NULL,NULL,NULL,292,X'01A2B99E90B32549254A28448CA7F96B',NULL,X'01A2BC77BB12F91D4AF2D4D48FAADC7C',4);
INSERT INTO "events" VALUES(493,NULL,NULL,NULL,0,NULL,1798459463.298095,NULL,NULL,NULL,302,X'01A2B99E90E0297BFC7D196CDE3119E5',NULL,X'01A2BC899682F270601A760B945E2EEA',4);
INSERT INTO "events" VALUES(494,NULL,NULL,NULL,0,NULL,1798459463.298095,NULL,NULL,NULL,303,X'01A2B99E90E0297BFC7D196CDE3119E5',NULL,X'01A2BC899682F270601A760B945E2EEA',4);
INSERT INTO "events" VALUES(495,NULL,NULL,NULL,0,NULL,1798459463.298095,NULL,NULL,NULL,296,X'01A2B99E90E0297BFC7D196CDE3119E5',NULL,X'01A2BC899682F270601A760B945E2EEA',4);
INSERT INTO "events" VALUES(496,NULL,NULL,NULL,0,NULL,1798459463.298095,NULL,NULL,NULL,297,X'01A2B99E90E0297BFC7D196CDE3119E5',NULL,X'01A2BC899682F270601A760B945E2EEA',4);
INSERT INTO "events" VALUES(497,NULL,NULL,NULL,0,NULL,1798459463.298095,NULL,NULL,NULL,298,X'01A2B99E90E0297BFC7D196CDE3119E5',NULL,X'01A2BC899682F270601A760B945E2EEA',4);
INSERT INTO "events" VALUES(502,NULL,NULL,NULL,0,NULL,1798460663.2980959,NULL,NULL,NULL,304,X'01A2B99E91061354172874780E767B51',NULL,X'01A2BC9BE602E8F9A6A10EBF97966316',4);
INSERT INTO "events" VALUES(503,NULL,NULL,NULL,0,NULL,1798460663.2980959,NULL,NULL,NULL,305,X'01A2B99E91061354172874780E767B51',NULL,X'01A2BC9BE602E8F9A6A10EBF97966316',4);
INSERT INTO "events" VALUES(504,NULL,NULL,NULL,0,NULL,1798460663.2980959,NULL,NULL,NULL,306,X'01A2B99E91061354172874780E767B51',NULL,X'01A2BC9BE602E8F9A6A10EBF97966316',4);
INSERT INTO "events" VALUES(505,NULL,NULL,NULL,0,NULL,1798460663.2980959,NULL,NULL,NULL,307,X'01A2B99E91061354172874780E767B51',NULL,X'01A2BC9BE602E8F9A6A10EBF97966316',4);
INSERT INTO "events" VALUES(507,NULL,NULL,NULL,0,NULL,1798460843.3080959,NULL,NULL,NULL,305,X'01A2B99E91061354172874780E767B51',NULL,X'01A2BC9BE602E8F9A6A10EBF97966316',4);
INSERT INTO "events" VALUES(508,NULL,NULL,NULL,0,NULL,1798460843.3080959,NULL,NULL,NULL,308,X'01A2B99E91061354172874780E767B51',NULL,X'01A2BC9BE602E8F9A6A10EBF97966316',4);
INSERT INTO "events" VALUES(509,NULL,NULL,NULL,0,NULL,1798460843.3080959,NULL,NULL,NULL,309,X'01A2B99E91061354172874780E767B51',NULL,X'01A2BC9BE602E8F9A6A10EBF97966316',4);
INSERT INTO "events" VALUES(510,NULL,NULL,NULL,0,NULL,1798460843.3080959,NULL,NULL,NULL,310,X'01A2B99E91061354172874780E767B51',NULL,X'01A2BC9BE602E8F9A6A10EBF97966316',7);
INSERT INTO "events" VALUES(513,NULL,NULL,NULL,0,NULL,1798461443.01,NULL,NULL,NULL,304,X'01A2B99E9144C544A98A4AE0134F9F33',NULL,X'01A2BCA7CBC235756E40CD9349DCD31D',4);
INSERT INTO "events" VALUES(514,NULL,NULL,NULL,0,NULL,1798461443.01,NULL,NULL,NULL,311,X'01A2B99E9144C544A98A4AE0134F9F33',NULL,X'01A2BCA7CBC235756E40CD9349DCD31D',4);
INSERT INTO "events" VALUES(515,NULL,NULL,NULL,0,NULL,1798461443.01,NULL,NULL,NULL,312,X'01A2B99E9144C544A98A4AE0134F9F33',NULL,X'01A2BCA7CBC235756E40CD9349DCD31D',4);
INSERT INTO "events" VALUES(516,NULL,NULL,NULL,0,NULL,1798461443.01,NULL,NULL,NULL,307,X'01A2B99E9144C544A98A4AE0134F9F33',NULL,X'01A2BCA7CBC235756E40CD9349DCD31D',4);
INSERT INTO "events" VALUES(518,NULL,NULL,NULL,0,NULL,1798461623.02,NULL,NULL,NULL,311,X'01A2B99E9144C544A98A4AE0134F9F33',NULL,X'01A2BCA7CBC235756E40CD9349DCD31D',4);
INSERT INTO "events" VALUES(519,NULL,NULL,NULL,0,NULL,1798461623.02,NULL,NULL,NULL,313,X'01A2B99E9144C544A98A4AE0134F9F33',NULL,X'01A2BCA7CBC235756E40CD9349DCD31D',4);
INSERT INTO "events" VALUES(520,NULL,NULL,NULL,0,NULL,1798461623.02,NULL,NULL,NULL,314,X'01A2B99E9144C544A98A4AE0134F9F33',NULL,X'01A2BCA7CBC235756E40CD9349DCD31D',4);
INSERT INTO "events" VALUES(521,NULL,NULL,NULL,0,NULL,1798461623.02,NULL,NULL,NULL,315,X'01A2B99E9144C544A98A4AE0134F9F33',NULL,X'01A2BCA7CBC235756E40CD9349DCD31D',7);
INSERT INTO "events" VALUES(525,NULL,NULL,NULL,0,NULL,1798462823.01,NULL,NULL,NULL,304,X'01A2B99E918E86D10F61C193D703AC29',NULL,X'01A2BCBCDA62ED0C241A8FAF13C370C9',4);
INSERT INTO "events" VALUES(526,NULL,NULL,NULL,0,NULL,1798462823.01,NULL,NULL,NULL,316,X'01A2B99E918E86D10F61C193D703AC29',NULL,X'01A2BCBCDA62ED0C241A8FAF13C370C9',4);
INSERT INTO "events" VALUES(527,NULL,NULL,NULL,0,NULL,1798462823.01,NULL,NULL,NULL,317,X'01A2B99E918E86D10F61C193D703AC29',NULL,X'01A2BCBCDA62ED0C241A8FAF13C370C9',4);
INSERT INTO "events" VALUES(528,NULL,NULL,NULL,0,NULL,1798462823.01,NULL,NULL,NULL,307,X'01A2B99E918E86D10F61C193D703AC29',NULL,X'01A2BCBCDA62ED0C241A8FAF13C370C9',4);
INSERT INTO "events" VALUES(531,NULL,NULL,NULL,0,NULL,1798463003.01,NULL,NULL,NULL,316,X'01A2B99E918E86D10F61C193D703AC29',NULL,X'01A2BCBCDA62ED0C241A8FAF13C370C9',4);
INSERT INTO "events" VALUES(532,NULL,NULL,NULL,0,NULL,1798463003.01,NULL,NULL,NULL,318,X'01A2B99E918E86D10F61C193D703AC29',NULL,X'01A2BCBCDA62ED0C241A8FAF13C370C9',4);
INSERT INTO "events" VALUES(533,NULL,NULL,NULL,0,NULL,1798463003.01,NULL,NULL,NULL,319,X'01A2B99E918E86D10F61C193D703AC29',NULL,X'01A2BCBCDA62ED0C241A8FAF13C370C9',4);
INSERT INTO "events" VALUES(534,NULL,NULL,NULL,0,NULL,1798463003.01,NULL,NULL,NULL,320,X'01A2B99E918E86D10F61C193D703AC29',NULL,X'01A2BCBCDA62ED0C241A8FAF13C370C9',7);
INSERT INTO "events" VALUES(541,NULL,NULL,NULL,0,NULL,1798464803.01,NULL,NULL,NULL,304,X'01A2B99E91E366766B8D37D8649186D1',NULL,X'01A2BCDB10C279BEF0FF28B9B8723625',4);
INSERT INTO "events" VALUES(542,NULL,NULL,NULL,0,NULL,1798464803.01,NULL,NULL,NULL,321,X'01A2B99E91E366766B8D37D8649186D1',NULL,X'01A2BCDB10C279BEF0FF28B9B8723625',4);
INSERT INTO "events" VALUES(543,NULL,NULL,NULL,0,NULL,1798464803.01,NULL,NULL,NULL,322,X'01A2B99E91E366766B8D37D8649186D1',NULL,X'01A2BCDB10C279BEF0FF28B9B8723625',4);
INSERT INTO "events" VALUES(544,NULL,NULL,NULL,0,NULL,1798464803.01,NULL,NULL,NULL,307,X'01A2B99E91E366766B8D37D8649186D1',NULL,X'01A2BCDB10C279BEF0FF28B9B8723625',4);
INSERT INTO "events" VALUES(546,NULL,NULL,NULL,0,NULL,1798464983.02,NULL,NULL,NULL,321,X'01A2B99E91E366766B8D37D8649186D1',NULL,X'01A2BCDB10C279BEF0FF28B9B8723625',4);
INSERT INTO "events" VALUES(547,NULL,NULL,NULL,0,NULL,1798464983.02,NULL,NULL,NULL,323,X'01A2B99E91E366766B8D37D8649186D1',NULL,X'01A2BCDB10C279BEF0FF28B9B8723625',4);
INSERT INTO "events" VALUES(548,NULL,NULL,NULL,0,NULL,1798464983.02,NULL,NULL,NULL,324,X'01A2B99E91E366766B8D37D8649186D1',NULL,X'01A2BCDB10C279BEF0FF28B9B8723625',4);
INSERT INTO "events" VALUES(549,NULL,NULL,NULL,0,NULL,1798464983.02,NULL,NULL,NULL,325,X'01A2B99E91E366766B8D37D8649186D1',NULL,X'01A2BCDB10C279BEF0FF28B9B8723625',7);
INSERT INTO "events" VALUES(559,NULL,NULL,NULL,0,NULL,1798467383.01,NULL,NULL,NULL,304,X'01A2B99E9241DC9360C4A267BD281616',NULL,X'01A2BD026EE268FE52A2505C41FC8C42',4);
INSERT INTO "events" VALUES(560,NULL,NULL,NULL,0,NULL,1798467383.01,NULL,NULL,NULL,326,X'01A2B99E9241DC9360C4A267BD281616',NULL,X'01A2BD026EE268FE52A2505C41FC8C42',4);
INSERT INTO "events" VALUES(561,NULL,NULL,NULL,0,NULL,1798467383.01,NULL,NULL,NULL,327,X'01A2B99E9241DC9360C4A267BD281616',NULL,X'01A2BD026EE268FE52A2505C41FC8C42',4);
INSERT INTO "events" VALUES(562,NULL,NULL,NULL,0,NULL,1798467383.01,NULL,NULL,NULL,307,X'01A2B99E9241DC9360C4A267BD281616',NULL,X'01A2BD026EE268FE52A2505C41FC8C42',4);
INSERT INTO "events" VALUES(563,NULL,NULL,NULL,0,NULL,1798467383.2981,NULL,NULL,NULL,NULL,X'01A2BD02700268B72389830F3B4AEDAC',NULL,NULL,8);
INSERT INTO "events" VALUES(808,NULL,NULL,NULL,0,NULL,1798467563.2981,NULL,NULL,NULL,NULL,X'01A2BD052F22665BF671A9CF31131554',NULL,NULL,10);
INSERT INTO "events" VALUES(815,NULL,NULL,NULL,0,NULL,1798467563.2981,NULL,NULL,NULL,329,X'01A2B99E94899C8D530272816F038F19',NULL,NULL,4);
INSERT INTO "events" VALUES(816,NULL,NULL,NULL,0,NULL,1798467563.2981,NULL,NULL,NULL,259,X'01A2B99E948AB533544634AB1E9662B7',NULL,NULL,4);
INSERT INTO "events" VALUES(817,NULL,NULL,NULL,0,NULL,1798467563.2981,NULL,NULL,NULL,260,X'01A2B99E948B77F591A73B53A8293453',NULL,X'01A2B99E948AB533544634AB1E9662B7',4);
INSERT INTO "events" VALUES(818,NULL,NULL,NULL,0,NULL,1798467563.2981,NULL,NULL,NULL,261,X'01A2B99E94982F8E29C850480FBDD537',NULL,X'01A2B99E948AB533544634AB1E9662B7',4);
INSERT INTO "events" VALUES(819,NULL,NULL,NULL,0,NULL,1798470383.01,NULL,NULL,NULL,304,X'01A2B99E94E63B3F3BBFDDF8B85C96C7',NULL,X'01A2BD3035A285C919CD692C80F2B364',4);
INSERT INTO "events" VALUES(821,NULL,NULL,NULL,0,NULL,1798489163.298116,NULL,NULL,NULL,331,X'01A2B99E971AFBE54067C24D140BCFC6',X'00000000000000000000000FAC71CE01',NULL,4);
INSERT INTO "events" VALUES(823,NULL,NULL,NULL,0,NULL,1798492763.2981191,NULL,NULL,NULL,NULL,X'01A2BE85B4A28DD7029BF6C94CA5FD6A',NULL,NULL,8);
CREATE TABLE migration_changes (
	migration_id VARCHAR(255) NOT NULL, 
	version SMALLINT NOT NULL, 
	PRIMARY KEY (migration_id)
);
CREATE TABLE recorder_runs (
	run_id INTEGER NOT NULL, 
	start DATETIME NOT NULL, 
	"end" DATETIME, 
	closed_incorrect BOOLEAN NOT NULL, 
	created DATETIME NOT NULL, 
	PRIMARY KEY (run_id)
);
INSERT INTO "recorder_runs" VALUES(1,'2026-12-27 22:28:23.298059','2026-12-28 14:16:23.298100',0,'2026-12-27 22:28:23.298059');
INSERT INTO "recorder_runs" VALUES(2,'2026-12-28 14:19:23.298100','2026-12-28 21:19:23.298119',0,'2026-12-28 14:19:23.298100');
CREATE TABLE schema_changes (
	change_id INTEGER NOT NULL, 
	schema_version INTEGER, 
	changed DATETIME NOT NULL, 
	PRIMARY KEY (change_id)
);
INSERT INTO "schema_changes" VALUES(1,53,'2026-12-27 22:28:23.298059');
CREATE TABLE state_attributes (
	attributes_id INTEGER NOT NULL, 
	hash BIGINT, 
	shared_attrs TEXT, 
	PRIMARY KEY (attributes_id)
);
CREATE TABLE states (
	state_id INTEGER NOT NULL, 
	entity_id CHAR(0), 
	state VARCHAR(255), 
	attributes CHAR(0), 
	event_id SMALLINT, 
	last_changed CHAR(0), 
	last_changed_ts FLOAT, 
	last_reported_ts FLOAT, 
	last_updated CHAR(0), 
	last_updated_ts FLOAT, 
	old_state_id INTEGER, 
	attributes_id INTEGER, 
	context_id CHAR(0), 
	context_user_id CHAR(0), 
	context_parent_id CHAR(0), 
	origin_idx SMALLINT, 
	context_id_bin BLOB, 
	context_user_id_bin BLOB, 
	context_parent_id_bin BLOB, 
	metadata_id INTEGER, 
	PRIMARY KEY (state_id), 
	FOREIGN KEY(old_state_id) REFERENCES states (state_id), 
	FOREIGN KEY(attributes_id) REFERENCES state_attributes (attributes_id), 
	FOREIGN KEY(metadata_id) REFERENCES states_meta (metadata_id)
);
INSERT INTO "states" VALUES(140,NULL,'on',NULL,NULL,NULL,NULL,1798435703.2980781,NULL,1798435703.2980781,NULL,NULL,NULL,NULL,NULL,0,X'01A2BB1F0A023E8DDA75CDB03913EFF9',NULL,NULL,140);
INSERT INTO "states" VALUES(141,NULL,'unavailable',NULL,NULL,NULL,NULL,1798435703.2980781,NULL,1798435703.2980781,NULL,NULL,NULL,NULL,NULL,0,X'01A2BB1F0A02B26B72D80ACB83DD66C7',NULL,NULL,141);
INSERT INTO "states" VALUES(142,NULL,'unavailable',NULL,NULL,NULL,NULL,1798435703.2980781,NULL,1798435703.2980781,NULL,NULL,NULL,NULL,NULL,0,X'01A2BB1F0A02E0966E11EBE9877286A6',NULL,NULL,142);
INSERT INTO "states" VALUES(143,NULL,'unavailable',NULL,NULL,NULL,NULL,1798435703.2980781,NULL,1798435703.2980781,NULL,NULL,NULL,NULL,NULL,0,X'01A2BB1F0A0245AC0925D0B3164881D5',NULL,NULL,143);
INSERT INTO "states" VALUES(144,NULL,'off',NULL,NULL,NULL,NULL,NULL,NULL,1798437863.298079,NULL,NULL,NULL,NULL,NULL,0,X'01A2BB3FFF828AE9260916305F640484',NULL,NULL,140);
INSERT INTO "states" VALUES(145,NULL,'19',NULL,NULL,NULL,NULL,NULL,NULL,1798448663.2980869,NULL,NULL,NULL,NULL,NULL,0,X'01A2BBE4CB02A4BBACF0045806C30CEF',NULL,NULL,141);
INSERT INTO "states" VALUES(146,NULL,'19',NULL,NULL,NULL,NULL,NULL,NULL,1798448663.2980869,NULL,NULL,NULL,NULL,NULL,0,X'01A2BBE4CB02C62BA46EA482EE11B808',NULL,NULL,142);
INSERT INTO "states" VALUES(147,NULL,'19',NULL,NULL,NULL,NULL,NULL,NULL,1798448663.2980869,NULL,NULL,NULL,NULL,NULL,0,X'01A2BBE4CB02D8D7F3A56D8B51C6B316',NULL,NULL,143);
INSERT INTO "states" VALUES(287,NULL,'unavailable',NULL,NULL,NULL,NULL,NULL,NULL,1798467563.2981,NULL,NULL,NULL,NULL,NULL,0,X'01A2BD052F22B94DDF0DC0E2C0599458',NULL,NULL,144);
INSERT INTO "states" VALUES(290,NULL,'unavailable',NULL,NULL,NULL,NULL,NULL,NULL,1798467563.2981,NULL,NULL,NULL,NULL,NULL,0,X'01A2BD052F22298000F3AF2051F2C20B',NULL,NULL,147);
INSERT INTO "states" VALUES(293,NULL,'unavailable',NULL,NULL,NULL,NULL,NULL,NULL,1798467563.2981,NULL,NULL,NULL,NULL,NULL,0,X'01A2BD052F2261C187C85835DA3DACF8',NULL,NULL,150);
INSERT INTO "states" VALUES(296,NULL,'unavailable',NULL,NULL,NULL,NULL,NULL,NULL,1798467563.2981,NULL,NULL,NULL,NULL,NULL,0,X'01A2BD052F22D7B9E45FA88A7B1E8EB7',NULL,NULL,153);
CREATE TABLE states_meta (
	metadata_id INTEGER NOT NULL, 
	entity_id VARCHAR(255), 
	PRIMARY KEY (metadata_id)
);
INSERT INTO "states_meta" VALUES(140,'binary_sensor.coupure_secteur');
INSERT INTO "states_meta" VALUES(141,'sensor.temperature_cave');
INSERT INTO "states_meta" VALUES(142,'sensor.temperature_garage');
INSERT INTO "states_meta" VALUES(143,'sensor.temperature_sdb_enfants');
INSERT INTO "states_meta" VALUES(144,'sensor.pression_chambre_enfants');
INSERT INTO "states_meta" VALUES(147,'sensor.temperature_bobst');
INSERT INTO "states_meta" VALUES(150,'sensor.temperature_komori');
INSERT INTO "states_meta" VALUES(153,'sensor.temperature_media');
CREATE INDEX ix_event_data_hash ON event_data (hash);
CREATE UNIQUE INDEX ix_event_types_event_type ON event_types (event_type);
CREATE INDEX ix_state_attributes_hash ON state_attributes (hash);
CREATE UNIQUE INDEX ix_states_meta_entity_id ON states_meta (entity_id);
CREATE INDEX ix_recorder_runs_start_end ON recorder_runs (start, "end");
CREATE INDEX ix_events_time_fired_ts ON events (time_fired_ts);
CREATE INDEX ix_events_data_id ON events (data_id);
CREATE INDEX ix_events_context_id_bin ON events (context_id_bin);
CREATE INDEX ix_events_event_type_id_time_fired_ts ON events (event_type_id, time_fired_ts);
CREATE INDEX ix_states_attributes_id ON states (attributes_id);
CREATE INDEX ix_states_context_id_bin ON states (context_id_bin);
CREATE INDEX ix_states_metadata_id_last_updated_ts ON states (metadata_id, last_updated_ts);
CREATE INDEX ix_states_old_state_id ON states (old_state_id);
CREATE INDEX ix_states_last_updated_ts ON states (last_updated_ts);
COMMIT;
