# © 2026 Solvos Consultoría Informática (<http://www.solvos.es>)
# License AGPL-3.0 - See http://www.gnu.org/licenses/agpl-3.0.html

from odoo.tests import tagged
from odoo.tests.common import HttpCase, TransactionCase

from ..hooks import pre_init_hook


class TestCalendarPartnerColor(TransactionCase):
    def test_default_color(self):
        partners = self.env["res.partner"].create(
            [{"name": "Attendee %s" % number} for number in range(20)]
        )
        self.assertTrue(all(0 <= color <= 29 for color in partners.mapped("color")))

    def test_pre_init_hook(self):
        partners = self.env["res.partner"].create(
            [{"name": "No color", "color": 0}, {"name": "Color", "color": 5}]
        )
        partners.flush_recordset()
        pre_init_hook(self.env)
        partners.invalidate_recordset()
        self.assertEqual(partners[0].color, partners[0].id % 30)
        self.assertEqual(partners[1].color, 5)


@tagged("post_install", "-at_install")
class TestCalendarPartnerColorJS(HttpCase):
    def test_attendee_calendar_color(self):
        self.browser_js(
            "/web/tests?filter=calendar_partner_color",
            "",
            login="admin",
            timeout=1800,
        )
