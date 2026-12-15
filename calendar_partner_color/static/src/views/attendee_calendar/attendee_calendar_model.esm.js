/** @odoo-module **/

/* © 2026 Solvos Consultoría Informática (<http://www.solvos.es>)
 * License AGPL-3.0 - See http://www.gnu.org/licenses/agpl-3.0.html */

import {AttendeeCalendarModel} from "@calendar/views/attendee_calendar/attendee_calendar_model";
import {patch} from "@web/core/utils/patch";

patch(AttendeeCalendarModel.prototype, {
    /**
     * @override
     * Replace the color computed from the partner ID by the partner's color
     */
    async updateAttendeeData(data) {
        await super.updateAttendeeData(...arguments);
        const records = Object.values(data.records);
        const filters = data.filterSections.partner_ids?.filters || [];
        const colors = await this.getPartnerColors([
            ...records.map((record) => record.attendeeId),
            ...filters.map((filter) => filter.value),
        ]);
        for (const record of records) {
            record.colorIndex = colors.get(record.attendeeId) || record.colorIndex;
        }
        for (const filter of filters) {
            filter.colorIndex = colors.get(filter.value) || filter.colorIndex;
        }
    },

    async getPartnerColors(values) {
        // The "Everybody" filter value is not a partner ID
        const partnerIds = [...new Set(values.filter(Number.isInteger))];
        if (!partnerIds.length) {
            return new Map();
        }
        const partners = await this.orm.searchRead(
            "res.partner",
            [["id", "in", partnerIds]],
            ["color"],
            {context: {active_test: false}}
        );
        return new Map(partners.map((partner) => [partner.id, partner.color]));
    },
});
