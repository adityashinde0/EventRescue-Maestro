"""
Unit tests for UiPath Integration Service Connector Stubs (tests/test_connectors.py)
Verifies health checks, communication channels, payload signatures, and integration service contracts.
"""

import unittest
from src.connectors import (
    BaseConnector,
    TwilioSMSConnector,
    SendGridEmailConnector,
    OpsChatConnector,
    TicketmasterAPIConnector,
)


class TestConnectors(unittest.TestCase):
    def test_base_connector_health_check(self):
        connector = BaseConnector("Generic_IntegrationService")
        health = connector.health_check()
        self.assertEqual(health["service"], "Generic_IntegrationService")
        self.assertEqual(health["status"], "ONLINE")
        self.assertEqual(health["mode"], "MOCK_INTEGRATION_SERVICE")

    def test_twilio_sms_connector(self):
        twilio = TwilioSMSConnector()
        health = twilio.health_check()
        self.assertEqual(health["service"], "Twilio_IntegrationService")
        self.assertEqual(health["status"], "ONLINE")

        resp = twilio.broadcast_sms(
            message="Severe weather update: Concert relocated indoors to Pavilion Hall A.",
            audience_filter="ZONE-AMPHI-01",
        )
        self.assertEqual(resp["connector"], "Twilio_IntegrationService")
        self.assertEqual(resp["channel"], "SMS_BROADCAST")
        self.assertEqual(resp["status"], "QUEUED_FOR_DELIVERY")
        self.assertEqual(resp["dispatched_count"], 450)
        self.assertIn("Severe weather update", resp["message_snippet"])

    def test_sendgrid_email_connector(self):
        sendgrid = SendGridEmailConnector()
        health = sendgrid.health_check()
        self.assertEqual(health["service"], "SendGrid_IntegrationService")
        self.assertEqual(health["status"], "ONLINE")

        resp = sendgrid.send_vendor_notice(
            vendor_id="VEND-FOOD-01",
            subject="Pitch Relocation Notice - Annex Hall B",
            body="Your pitch has been reassigned to covered Annex Hall B due to pitch flooding.",
        )
        self.assertEqual(resp["connector"], "SendGrid_IntegrationService")
        self.assertEqual(resp["vendor_id"], "VEND-FOOD-01")
        self.assertEqual(resp["channel"], "EMAIL_DISPATCH")
        self.assertEqual(resp["status"], "SENT")
        self.assertEqual(resp["subject"], "Pitch Relocation Notice - Annex Hall B")

    def test_ops_chat_connector(self):
        chat = OpsChatConnector()
        health = chat.health_check()
        self.assertEqual(health["service"], "MicrosoftTeams_IntegrationService")
        self.assertEqual(health["status"], "ONLINE")

        brief = {
            "escalation_id": "ESC-TEST-9988",
            "case_id": "CASE-SUMMERFEST-001",
            "reason": "Permanent schedule API failure (404)",
            "urgency": "HIGH",
        }
        resp = chat.post_escalation_alert(brief)
        self.assertEqual(resp["connector"], "MicrosoftTeams_IntegrationService")
        self.assertEqual(resp["channel"], "INCIDENT_COMMAND_WAR_ROOM")
        self.assertEqual(resp["status"], "DELIVERED")
        self.assertEqual(resp["escalation_id"], "ESC-TEST-9988")

    def test_ticketmaster_connector(self):
        tm = TicketmasterAPIConnector()
        health = tm.health_check()
        self.assertEqual(health["service"], "Ticketmaster_IntegrationService")
        self.assertEqual(health["status"], "ONLINE")

        resp = tm.switch_scanner_mode(
            zone_id="ZONE-CONCOURSE-EAST",
            mode="OFFLINE_CACHED_QR",
        )
        self.assertEqual(resp["connector"], "Ticketmaster_IntegrationService")
        self.assertEqual(resp["zone_id"], "ZONE-CONCOURSE-EAST")
        self.assertEqual(resp["requested_mode"], "OFFLINE_CACHED_QR")
        self.assertEqual(resp["synchronized_scanners"], 8)
        self.assertEqual(resp["status"], "ACTIVE_OFFLINE_CACHE")


if __name__ == "__main__":
    unittest.main()
