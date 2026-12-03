# Copyright 2026 Daniel Haag
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

{
    "name": "Calendar Attendee Single Event",
    "summary": "Show a shared event once in the attendee calendar",
    "version": "19.0.1.0.0",
    "license": "LGPL-3",
    "category": "Productivity/Calendar",
    "author": "Daniel Haag, Odoo Community Association (OCA)",
    "website": "https://github.com/OCA/calendar",
    "depends": ["calendar"],
    "assets": {
        "web.assets_backend": [
            "calendar_attendee_single_event/static/src/**/*",
        ],
        "web.assets_unit_tests": [
            "calendar_attendee_single_event/static/tests/**/*",
        ],
    },
    "installable": True,
}
