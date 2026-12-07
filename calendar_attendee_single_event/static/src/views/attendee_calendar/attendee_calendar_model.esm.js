import {AttendeeCalendarModel} from "@calendar/views/attendee_calendar/attendee_calendar_model";
import {patch} from "@web/core/utils/patch";
import {user} from "@web/core/user";

/**
 * In 19.0 the attendee calendar draws one copy of an event for each active
 * attendee filter: the "Everybody's calendars" filter, which used to show
 * each event once, is no longer created. A meeting of several colleagues
 * then fills the week view with identical copies.
 *
 * This patch keeps one copy per event. The view has no extension point for
 * this: the copies are made inside updateAttendeeData.
 */
patch(AttendeeCalendarModel.prototype, {
    async updateAttendeeData(data) {
        const res = await super.updateAttendeeData(...arguments);
        const copiesByEvent = new Map();
        for (const record of Object.values(data.records)) {
            if (!copiesByEvent.has(record.id)) {
                copiesByEvent.set(record.id, []);
            }
            copiesByEvent.get(record.id).push(record);
        }
        const records = {};
        for (const [eventId, copies] of copiesByEvent) {
            let record = copies.find((copy) => copy.isCurrentPartner);
            if (!record) {
                record =
                    copies.length > 1
                        ? this.makeSharedRecord(copies[0], data)
                        : copies[0];
            }
            record._recordId = eventId;
            records[eventId] = record;
        }
        data.records = records;
        return res;
    },

    /**
     * Turn the copy of another attendee into a record seen from the current
     * user, as Odoo did with the "Everybody's calendars" filter. Otherwise
     * deleting it would decline the invitation of that other attendee.
     *
     * @param {Object} copy a copy of the event made for one attendee
     * @param {Object} data the data of the model
     * @returns {Object} the record to display
     */
    makeSharedRecord(copy, data) {
        const record = {...copy};
        const organizerId =
            record.rawRecord.partner_id && record.rawRecord.partner_id[0];
        const userInfo = data.attendees.find(
            (info) => info.id === user.partnerId && info.event_id === record.id
        );
        record.attendeeId = organizerId;
        record.colorIndex = organizerId;
        record.attendeeStatus = userInfo && userInfo.status;
        record.isAlone = Boolean(userInfo && userInfo.is_alone);
        record.isCurrentPartner = Boolean(userInfo);
        record.calendarAttendeeId = userInfo && userInfo.attendee_id;
        return record;
    },
});
