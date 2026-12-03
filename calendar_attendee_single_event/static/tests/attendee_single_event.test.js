import {beforeEach, describe, expect, test} from "@odoo/hoot";
import {
    makeMockServer,
    mountView,
    onRpc,
    preloadBundle,
    serverState,
} from "@web/../tests/web_test_helpers";
import {changeScale} from "@web/../tests/views/calendar/calendar_test_helpers";
import {defineCalendarModels} from "@calendar/../tests/calendar_test_helpers";
import {mockDate} from "@odoo/hoot-mock";

describe.current.tags("desktop");
defineCalendarModels();
preloadBundle("web.fullcalendar_lib");

const arch = `
    <calendar js_class="attendee_calendar" date_start="start" date_stop="stop"
        all_day="allday" mode="week">
        <field name="partner_ids" filters="1" write_model="calendar.filters"
            write_field="partner_id" filter_field="partner_checked"
            avatar_field="avatar_128"/>
        <field name="partner_id"/>
        <field name="start"/>
        <field name="stop"/>
        <field name="allday"/>
    </calendar>
`;

let pyEnv = null;
let partnerIds = [];

function createEvent(attendeeIds) {
    return pyEnv["calendar.event"].create({
        name: "Shared event",
        start: "2016-12-13 10:00:00",
        stop: "2016-12-13 11:00:00",
        partner_id: partnerIds[0],
        partner_ids: attendeeIds,
    });
}

function mockAttendeeDetail(eventId, statuses) {
    onRpc("res.partner", "get_attendee_detail", () =>
        statuses.map(([partnerId, status], index) => ({
            id: partnerId,
            event_id: eventId,
            attendee_id: index + 1,
            status,
            is_alone: false,
        }))
    );
}

beforeEach(async () => {
    mockDate("2016-12-12 08:00:00", 0);
    ({env: pyEnv} = await makeMockServer());
    partnerIds = pyEnv["res.partner"].create([
        {name: "Partner 1"},
        {name: "Partner 2"},
    ]);
    pyEnv["calendar.filters"].create(
        partnerIds.map((partnerId) => ({
            partner_id: partnerId,
            partner_checked: true,
            user_id: serverState.userId,
        }))
    );
    onRpc("res.users", "has_group", () => true);
    onRpc("res.users", "check_synchronization_status", () => ({}));
    onRpc("/calendar/check_credentials", () => ({}));
});

test("an event with several shown attendees is drawn once", async () => {
    const eventId = createEvent([serverState.partnerId, ...partnerIds]);
    onRpc("res.partner", "get_attendee_detail", () => []);
    await mountView({type: "calendar", resModel: "calendar.event", arch});
    await changeScale("week");
    expect(".o_event").toHaveCount(1);
    expect(`.o_event[data-event-id="${eventId}"]`).toHaveCount(1);
});

test("the copy of the current user is kept", async () => {
    const eventId = createEvent([serverState.partnerId, ...partnerIds]);
    mockAttendeeDetail(eventId, [
        [partnerIds[0], "accepted"],
        [serverState.partnerId, "declined"],
        [partnerIds[1], "tentative"],
    ]);
    await mountView({type: "calendar", resModel: "calendar.event", arch});
    await changeScale("week");
    expect(".o_event").toHaveCount(1);
    expect(".o_event").toHaveClass("o_attendee_status_declined");
});

test("without the current user, no other attendee's answer is shown", async () => {
    const eventId = createEvent(partnerIds);
    mockAttendeeDetail(eventId, [
        [partnerIds[0], "accepted"],
        [partnerIds[1], "tentative"],
    ]);
    await mountView({type: "calendar", resModel: "calendar.event", arch});
    await changeScale("week");
    expect(`.o_event[data-event-id="${eventId}"]`).toHaveCount(1);
    expect(".o_event").not.toHaveClass("o_attendee_status_accepted");
    expect(".o_event").not.toHaveClass("o_attendee_status_tentative");
});
