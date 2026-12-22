# Copyright 2026 Michael Tietz (MT Software) <mtietz@mt-software.de>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from datetime import date

from odoo.exceptions import UserError, ValidationError

from odoo.addons.base.tests.common import BaseCommon


class TestCalendarPublicHolidayTemplate(BaseCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.holiday_model = cls.env["calendar.public.holiday"]
        cls.country = cls.env["res.country"].create({"name": "Country 1", "code": "XX"})
        cls.state = cls.env["res.country.state"].create(
            {"name": "State 1", "code": "S1", "country_id": cls.country.id}
        )
        cls.template_model = cls.env["calendar.public.holiday.template"]
        cls.template = cls.template_model.create(
            {
                "name": "Country 1",
                "country_id": cls.country.id,
                "line_ids": [
                    (0, 0, {"name": "New Year", "date": "2000-01-01"}),
                    (
                        0,
                        0,
                        {
                            "name": "Christmas",
                            "date": "2000-12-25",
                            "state_ids": [(6, 0, cls.state.ids)],
                        },
                    ),
                    (0, 0, {"name": "Easter Sunday", "date_type": "easter"}),
                    (
                        0,
                        0,
                        {
                            "name": "Good Friday",
                            "date_type": "easter",
                            "day_offset": -2,
                        },
                    ),
                    (
                        0,
                        0,
                        {
                            "name": "Ascension Day",
                            "date_type": "easter",
                            "day_offset": 39,
                        },
                    ),
                ],
            }
        )

    def _get_dates(self, public_holiday):
        return {line.name: line.date for line in public_holiday.line_ids}

    def test_create_public_holidays(self):
        public_holiday = self.template.create_public_holidays(2024)
        self.assertEqual(public_holiday.year, 2024)
        self.assertEqual(public_holiday.country_id, self.country)
        self.assertEqual(
            self._get_dates(public_holiday),
            {
                "New Year": date(2024, 1, 1),
                "Christmas": date(2024, 12, 25),
                "Easter Sunday": date(2024, 3, 31),
                "Good Friday": date(2024, 3, 29),
                "Ascension Day": date(2024, 5, 9),
            },
        )
        lines = public_holiday.line_ids
        christmas = lines.filtered(lambda line: line.name == "Christmas")
        self.assertEqual(christmas.state_ids, self.state)
        self.assertFalse(christmas.variable_date)
        easter = lines.filtered(lambda line: line.name == "Easter Sunday")
        self.assertTrue(easter.variable_date)
        self.assertFalse(easter.state_ids)

    def test_create_public_holidays_keeps_other_holidays(self):
        public_holiday = self.holiday_model.create(
            {
                "year": 2025,
                "country_id": self.country.id,
                "line_ids": [(0, 0, {"name": "Manual Holiday", "date": "2025-06-01"})],
            }
        )
        result = self.template.create_public_holidays(2025)
        self.assertEqual(result, public_holiday)
        self.assertIn("Manual Holiday", public_holiday.line_ids.mapped("name"))
        self.assertEqual(len(public_holiday.line_ids), 6)
        self.assertEqual(
            self._get_dates(public_holiday)["Easter Sunday"], date(2025, 4, 20)
        )
        template_lines = public_holiday.line_ids.filtered("template_id")
        self.assertEqual(len(template_lines), 5)
        self.assertEqual(template_lines.template_id, self.template)

    def test_create_public_holidays_replaces_own_holidays(self):
        public_holiday = self.template.create_public_holidays(2025)
        old_lines = public_holiday.line_ids
        self.template.line_ids.filtered(lambda line: line.name == "New Year").unlink()
        self.template.create_public_holidays(2025)
        self.assertFalse(old_lines.exists())
        self.assertEqual(len(public_holiday.line_ids), 4)
        self.assertNotIn("New Year", public_holiday.line_ids.mapped("name"))

    def test_create_public_holidays_several_templates(self):
        company_template = self.template_model.create(
            {
                "name": "Company Days Off",
                "country_id": self.country.id,
                "line_ids": [(0, 0, {"name": "Christmas Eve", "date": "2000-12-24"})],
            }
        )
        public_holiday = self.template.create_public_holidays(2025)
        company_template.create_public_holidays(2025)
        self.template.create_public_holidays(2025)
        self.assertEqual(len(public_holiday.line_ids), 6)
        christmas_eve = public_holiday.line_ids.filtered(
            lambda line: line.name == "Christmas Eve"
        )
        self.assertEqual(christmas_eve.template_id, company_template)

    def test_create_public_holidays_merge_same_date(self):
        # Ascension Day (Easter Sunday + 39 days) is on Labour Day in 2008
        self.template.line_ids = [(0, 0, {"name": "Labour Day", "date": "2000-05-01"})]
        public_holiday = self.template.create_public_holidays(2008)
        lines = public_holiday.line_ids.filtered(
            lambda line: line.date == date(2008, 5, 1)
        )
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines.name, "Ascension Day, Labour Day")
        self.assertTrue(lines.variable_date)
        self.assertEqual(len(public_holiday.line_ids), 5)

    def test_create_public_holidays_skip_conflict(self):
        public_holiday = self.holiday_model.create(
            {
                "year": 2025,
                "country_id": self.country.id,
                "line_ids": [(0, 0, {"name": "Manual Holiday", "date": "2025-01-01"})],
            }
        )
        public_holiday, skipped = self.template._generate_public_holidays(2025)
        self.assertEqual(len(skipped), 1)
        vals, existing = skipped[0]
        self.assertEqual(vals["name"], "New Year")
        self.assertEqual(existing, "Manual Holiday")
        self.assertNotIn("New Year", public_holiday.line_ids.mapped("name"))
        self.assertEqual(len(public_holiday.line_ids), 5)

    def test_create_public_holidays_skip_overlapping_states(self):
        state_2 = self.env["res.country.state"].create(
            {"name": "State 2", "code": "S2", "country_id": self.country.id}
        )
        self.template.line_ids = [
            (
                0,
                0,
                {
                    "name": "St. Stephen",
                    "date": "2000-12-25",
                    "state_ids": [(6, 0, (self.state | state_2).ids)],
                },
            ),
            (
                0,
                0,
                {
                    "name": "Regional Day",
                    "date": "2000-12-25",
                    "state_ids": [(6, 0, state_2.ids)],
                },
            ),
        ]
        public_holiday, skipped = self.template._generate_public_holidays(2025)
        self.assertEqual(
            sorted((vals["name"], existing) for vals, existing in skipped),
            [("St. Stephen", "Christmas")],
        )
        lines = public_holiday.line_ids.filtered(
            lambda line: line.date == date(2025, 12, 25)
        )
        self.assertEqual(
            {line.name: line.state_ids for line in lines},
            {"Christmas": self.state, "Regional Day": state_2},
        )

    def test_action_generate_public_holidays_skipped(self):
        self.holiday_model.create(
            {
                "year": 2026,
                "country_id": self.country.id,
                "line_ids": [(0, 0, {"name": "Manual Holiday", "date": "2026-01-01"})],
            }
        )
        self.template.generate_year = 2026
        action = self.template.action_generate_public_holidays()
        self.assertEqual(action["tag"], "display_notification")
        self.assertIn("New Year", action["params"]["message"])
        self.assertIn("Manual Holiday", action["params"]["message"])
        self.assertEqual(
            action["params"]["next"]["res_model"], "calendar.public.holiday"
        )

    def test_action_generate_public_holidays(self):
        self.template.generate_year = 2026
        action = self.template.action_generate_public_holidays()
        public_holiday = self.holiday_model.browse(action["res_id"])
        self.assertEqual(public_holiday.year, 2026)
        self.assertFalse(self.template.generate_year)
        with self.assertRaises(UserError):
            self.template.action_generate_public_holidays()
        self.assertEqual(
            self._get_dates(public_holiday)["Good Friday"], date(2026, 4, 3)
        )

    def test_next_year_wizard(self):
        public_holiday = self.template.create_public_holidays(2026)
        public_holiday.line_ids = [
            (0, 0, {"name": "Manual Holiday", "date": "2026-06-01"})
        ]
        wizard = self.env["calendar.public.holiday.next.year"].create(
            {"public_holiday_ids": [(6, 0, public_holiday.ids)]}
        )
        wizard.create_public_holidays()
        public_holiday = self.holiday_model.search(
            [("year", "=", 2027), ("country_id", "=", self.country.id)]
        )
        dates = self._get_dates(public_holiday)
        self.assertEqual(dates["Good Friday"], date(2027, 3, 26))
        self.assertEqual(dates["Manual Holiday"], date(2027, 6, 1))

    def test_calculated(self):
        self.template.line_ids = [
            (
                0,
                0,
                {
                    "name": "Repentance Day",
                    "date_type": "calculated",
                    "python_code": """
                        rd = relativedelta
                        day = datetime.date(year, 11, 22)
                        result = day + rd.relativedelta(weekday=rd.WE(-1))
                    """,
                },
            ),
            (
                0,
                0,
                {
                    "name": "Whit Monday",
                    "date_type": "calculated",
                    "python_code": "result = easter(year) + "
                    "datetime.timedelta(days=49)",
                    "day_offset": 1,
                },
            ),
        ]
        public_holiday = self.template.create_public_holidays(2024)
        dates = self._get_dates(public_holiday)
        self.assertEqual(dates["Repentance Day"], date(2024, 11, 20))
        self.assertEqual(dates["Whit Monday"], date(2024, 5, 20))
        line = public_holiday.line_ids.filtered(
            lambda line: line.name == "Repentance Day"
        )
        self.assertTrue(line.variable_date)
        public_holiday = self.template.create_public_holidays(2026)
        self.assertEqual(
            self._get_dates(public_holiday)["Repentance Day"], date(2026, 11, 18)
        )

    def test_calculated_code_required(self):
        with self.assertRaises(ValidationError):
            self.template.line_ids = [
                (0, 0, {"name": "Empty", "date_type": "calculated"})
            ]

    def test_calculated_invalid_syntax(self):
        with self.assertRaises(ValidationError):
            self.template.line_ids = [
                (
                    0,
                    0,
                    {
                        "name": "Invalid",
                        "date_type": "calculated",
                        "python_code": "result = (",
                    },
                )
            ]

    def test_calculated_no_date(self):
        self.template.line_ids = [
            (
                0,
                0,
                {
                    "name": "No Date",
                    "date_type": "calculated",
                    "python_code": "result = year",
                },
            )
        ]
        with self.assertRaises(UserError):
            self.template.create_public_holidays(2024)

    def test_fixed_date_required(self):
        with self.assertRaises(ValidationError):
            self.template.line_ids = [(0, 0, {"name": "No Date"})]

    def test_february_29_not_allowed(self):
        with self.assertRaises(ValidationError):
            self.template.line_ids = [(0, 0, {"name": "Leap", "date": "2000-02-29"})]
