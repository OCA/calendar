/** @odoo-module **/

/* © 2026 Solvos Consultoría Informática (<http://www.solvos.es>)
 * License AGPL-3.0 - See http://www.gnu.org/licenses/agpl-3.0.html */

/* global QUnit */

import {getFixture, patchDate, patchWithCleanup} from "@web/../tests/helpers/utils";
import {makeView, setupViewRegistries} from "@web/../tests/views/helpers";
import {browser} from "@web/core/browser/browser";
import {registry} from "@web/core/registry";
import {userService} from "@web/core/user_service";

const serviceRegistry = registry.category("services");
const uid = -1;

let target = null;
let serverData = null;
let partnerSearchReads = [];

/**
 * @param {Number} partnerId
 * @returns {HTMLElement} The attendee filter item of the given partner
 */
function getFilterItem(partnerId) {
    return [...target.querySelectorAll(".o_calendar_filter_item")].find((item) =>
        item.textContent.includes(`partner ${partnerId}`)
    );
}

/**
 * @param {HTMLElement} element
 * @param {String} prefix
 * @returns {String} Color class of the element, without its prefix
 */
function getColor(element, prefix) {
    return [...element.classList]
        .find((className) => className.startsWith(prefix))
        ?.slice(prefix.length);
}

/**
 * @returns {String[]} Colors of the rendered events. The test event is displayed once
 * per attendee, so there is one color for each of them
 */
function getEventColors() {
    return [...target.querySelectorAll(".fc-event")].map((element) =>
        getColor(element, "o_calendar_color_")
    );
}

async function makeAttendeeCalendar(partnerColors) {
    await makeView({
        type: "calendar",
        resModel: "event",
        serverData,
        arch: `
            <calendar js_class="attendee_calendar"
                      date_start="start"
                      date_stop="stop"
                      all_day="allday"
                      mode="month"
                      color="partner_ids">
                <field name="partner_ids"
                       filters="1"
                       widget="many2manyattendeeexpandable"
                       write_model="filter_partner"
                       write_field="partner_id"
                       filter_field="partner_checked"
                       avatar_field="avatar_128"
                />
            </calendar>
        `,
        mockRPC(route, args) {
            if (route === "/web/dataset/call_kw/res.users/has_group") {
                return Promise.resolve(true);
            } else if (
                route === "/web/dataset/call_kw/res.partner/get_attendee_detail"
            ) {
                return Promise.resolve([]);
            } else if (route === "/calendar/check_credentials") {
                return Promise.resolve({});
            } else if (route === "/web/dataset/call_kw/res.partner/search_read") {
                const domain = args.kwargs.domain;
                partnerSearchReads.push(domain);
                const [, , ids] = domain[0];
                return Promise.resolve(
                    ids
                        .filter((id) => id in partnerColors)
                        .map((id) => ({id, color: partnerColors[id]}))
                );
            }
        },
    });
}

QUnit.module("calendar_partner_color", ({beforeEach}) => {
    beforeEach(() => {
        // 2016-12-12 08:00:00
        patchDate(2016, 11, 12, 8, 0, 0);
        patchWithCleanup(browser, {
            setTimeout: (fn) => fn(),
            clearTimeout: () => undefined,
        });
        target = getFixture();
        partnerSearchReads = [];
        setupViewRegistries();
        serviceRegistry.add(
            "user",
            {
                ...userService,
                start() {
                    const fakeUserService = userService.start(...arguments);
                    Object.defineProperty(fakeUserService, "userId", {
                        get: () => uid,
                    });
                    return fakeUserService;
                },
            },
            {force: true}
        );
        serverData = {
            models: {
                event: {
                    fields: {
                        id: {string: "ID", type: "integer"},
                        user_id: {
                            string: "user",
                            type: "many2one",
                            relation: "user",
                            default: uid,
                        },
                        partner_id: {
                            string: "user",
                            type: "many2one",
                            relation: "partner",
                            related: "user_id.partner_id",
                            default: 1,
                        },
                        name: {string: "name", type: "char"},
                        start: {string: "start datetime", type: "datetime"},
                        stop: {string: "stop datetime", type: "datetime"},
                        allday: {string: "allday", type: "boolean"},
                        partner_ids: {
                            string: "attendees",
                            type: "one2many",
                            relation: "partner",
                        },
                    },
                    records: [
                        {
                            id: 1,
                            user_id: uid,
                            partner_id: 1,
                            name: "event 1",
                            start: "2016-12-12 10:00:00",
                            stop: "2016-12-12 11:00:00",
                            allday: false,
                            partner_ids: [1, 2],
                        },
                    ],
                    methods: {
                        check_access_rights() {
                            return Promise.resolve(true);
                        },
                    },
                },
                user: {
                    fields: {
                        id: {string: "ID", type: "integer"},
                        display_name: {string: "Displayed name", type: "char"},
                        partner_id: {
                            string: "partner",
                            type: "many2one",
                            relation: "partner",
                        },
                    },
                    records: [{id: uid, display_name: "user 1", partner_id: 1}],
                },
                partner: {
                    fields: {
                        id: {string: "ID", type: "integer"},
                        display_name: {string: "Displayed name", type: "char"},
                    },
                    records: [
                        {id: 1, display_name: "partner 1"},
                        {id: 2, display_name: "partner 2"},
                        {id: 3, display_name: "partner 3"},
                    ],
                },
                filter_partner: {
                    fields: {
                        id: {string: "ID", type: "integer"},
                        user_id: {string: "user", type: "many2one", relation: "user"},
                        partner_id: {
                            string: "partner",
                            type: "many2one",
                            relation: "partner",
                        },
                        partner_checked: {string: "checked", type: "boolean"},
                    },
                    records: [
                        {id: 1, user_id: uid, partner_id: 1, partner_checked: true},
                        {id: 2, user_id: uid, partner_id: 2, partner_checked: true},
                        {id: 3, user_id: uid, partner_id: 3, partner_checked: false},
                    ],
                },
            },
        };
    });

    QUnit.test("Filters and events use the partner color", async (assert) => {
        await makeAttendeeCalendar({1: 5, 2: 7, 3: 9});
        assert.strictEqual(getColor(getFilterItem(1), "o_cw_filter_color_"), "5");
        assert.strictEqual(getColor(getFilterItem(2), "o_cw_filter_color_"), "7");
        assert.deepEqual(getEventColors().sort(), ["5", "7"]);
    });

    QUnit.test("Filter of a partner without events keeps its color", async (assert) => {
        await makeAttendeeCalendar({1: 5, 2: 7, 3: 9});
        assert.strictEqual(getColor(getFilterItem(3), "o_cw_filter_color_"), "9");
    });

    QUnit.test("Partner without color keeps the standard one", async (assert) => {
        await makeAttendeeCalendar({1: 5, 2: 0, 3: 0});
        assert.strictEqual(getColor(getFilterItem(2), "o_cw_filter_color_"), "2");
        assert.strictEqual(getColor(getFilterItem(3), "o_cw_filter_color_"), "3");
        assert.deepEqual(getEventColors().sort(), ["2", "5"]);
    });

    QUnit.test("Partner colors are read with only one request", async (assert) => {
        await makeAttendeeCalendar({1: 5, 2: 7, 3: 9});
        assert.strictEqual(partnerSearchReads.length, 1);
        assert.deepEqual(partnerSearchReads[0][0], ["id", "in", [1, 2, 3]]);
    });
});
