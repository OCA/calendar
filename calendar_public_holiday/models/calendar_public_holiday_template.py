# Copyright 2026 Michael Tietz (MT Software) <mtietz@mt-software.de>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import api, fields, models
from odoo.exceptions import UserError


class CalendarPublicHolidayTemplate(models.Model):
    _name = "calendar.public.holiday.template"
    _description = "Calendar Public Holiday Template"
    _order = "name"

    name = fields.Char(
        required=True,
        help="Describes which holidays the template contains, e.g. the name of "
        "the country or 'Company Days Off'. Several templates can be used for the "
        "same country: generating a template only replaces the holidays it "
        "created.",
    )
    active = fields.Boolean(default=True)
    country_id = fields.Many2one("res.country", "Country")
    line_ids = fields.One2many(
        "calendar.public.holiday.template.line",
        "template_id",
        "Holidays",
    )
    generate_year = fields.Integer(
        "Year",
        copy=False,
        help="Year for which the public holidays are generated. It is reset "
        "after generating.",
    )

    def _prepare_public_holiday_line_vals(self, public_holiday):
        self.ensure_one()
        return [
            line._prepare_public_holiday_line_vals(public_holiday)
            for line in self.line_ids
        ]

    @api.model
    def _is_public_holiday_line_conflicting(self, vals, other):
        """Whether two public holiday lines would violate the uniqueness rule
        of calendar.public.holiday.line (see `_check_date_state_one`).

        :param vals: dict with the keys date and state_ids (set of ids)
        :param other: dict with the same keys
        """
        if vals["date"] != other["date"]:
            return False
        if not vals["state_ids"] and not other["state_ids"]:
            return True
        return bool(vals["state_ids"] & other["state_ids"])

    def _merge_public_holiday_line_vals(self, vals_list, existing_lines):
        """Resolve the conflicts between the holidays to create.

        Holidays of this template falling on the same date for the same states
        are merged into one holiday. A holiday conflicting with an existing one
        (e.g. created manually or by another template) or with a holiday of this
        template for other but overlapping states is skipped.

        :param vals_list: list of values of calendar.public.holiday.line
        :param existing_lines: calendar.public.holiday.line records to keep
        :return: tuple of the values to create and a list of the skipped
            holidays as tuples (values, name of the conflicting holiday)
        """
        existing = [
            {
                "date": line.date,
                "state_ids": set(line.state_ids.ids),
                "name": line.name,
            }
            for line in existing_lines
        ]
        to_create = []
        skipped = []
        for vals in vals_list:
            key = {"date": vals["date"], "state_ids": set(vals["state_ids"][0][2])}
            conflict = next(
                (
                    other
                    for other in existing
                    if self._is_public_holiday_line_conflicting(key, other)
                ),
                None,
            )
            if conflict:
                skipped.append((vals, conflict["name"]))
                continue
            same = next(
                (
                    (other_key, other_vals)
                    for other_key, other_vals in to_create
                    if other_key["date"] == key["date"]
                    and other_key["state_ids"] == key["state_ids"]
                ),
                None,
            )
            if same:
                same_vals = same[1]
                same_vals["name"] = f"{same_vals['name']}, {vals['name']}"
                same_vals["variable_date"] |= vals["variable_date"]
                continue
            conflict = next(
                (
                    other_vals
                    for other_key, other_vals in to_create
                    if self._is_public_holiday_line_conflicting(key, other_key)
                ),
                None,
            )
            if conflict:
                skipped.append((vals, conflict["name"]))
                continue
            to_create.append((key, vals))
        return [vals for __, vals in to_create], skipped

    def _generate_public_holidays(self, year):
        """Create the public holidays of this template for the given year.

        The holidays previously created by this template for the same year and
        country are replaced, other holidays are kept.
        :param year: year as integer
        :return: tuple of the calendar.public.holiday record and a list of the
            skipped holidays as tuples (values, name of the conflicting holiday)
        """
        self.ensure_one()
        public_holiday_model = self.env["calendar.public.holiday"]
        public_holiday = public_holiday_model.search(
            [("year", "=", year), ("country_id", "=", self.country_id.id)], limit=1
        )
        if public_holiday:
            public_holiday.line_ids.filtered(
                lambda line: line.template_id == self
            ).unlink()
        else:
            public_holiday = public_holiday_model.create(
                {"year": year, "country_id": self.country_id.id}
            )
        vals_list, skipped = self._merge_public_holiday_line_vals(
            self._prepare_public_holiday_line_vals(public_holiday),
            public_holiday.line_ids,
        )
        self.env["calendar.public.holiday.line"].create(vals_list)
        return public_holiday, skipped

    def create_public_holidays(self, year):
        """Create the public holidays of this template for the given year.

        See `_generate_public_holidays`.
        :param year: year as integer
        :return: calendar.public.holiday record
        """
        return self._generate_public_holidays(year)[0]

    def action_generate_public_holidays(self):
        self.ensure_one()
        if not self.generate_year:
            raise UserError(
                self.env._("Please set the year to generate the holidays for.")
            )
        public_holiday, skipped = self._generate_public_holidays(self.generate_year)
        self.generate_year = False
        action = {
            "type": "ir.actions.act_window",
            "name": self.env._("Public Holidays"),
            "res_model": public_holiday._name,
            "res_id": public_holiday.id,
            "view_mode": "form",
            "views": [(False, "form")],
        }
        if not skipped:
            return action
        holidays = "; ".join(
            self.env._(
                "%(name)s (%(date)s, existing: %(existing)s)",
                name=vals["name"],
                date=vals["date"],
                existing=existing,
            )
            for vals, existing in skipped
        )
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": self.env._("Some holidays were skipped"),
                "message": self.env._(
                    "The following holidays were not created because another "
                    "holiday already exists on the same date: %s",
                    holidays,
                ),
                "type": "warning",
                "sticky": True,
                "next": action,
            },
        }
