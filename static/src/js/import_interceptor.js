/** @odoo-module **/
import { patch } from "@web/core/utils/patch";
import { Component, useState, onMounted } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { registry } from "@web/core/registry";


class ImportHistoryPanel extends Component {
    static template = "import_export_history.ImportHistoryPanel";
    static props = { modelName: { type: String, optional: true } };

    setup() {
        this.rpc = useService("rpc");
        this.notification = useService("notification");
        this.action = useService("action");

        this.state = useState({
            histories: [],
            loading: true,
            error: null,
        });

        onMounted(() => this.loadHistories());
    }

    async loadHistories() {
        try {
            const result = await this.rpc("/import_export_history/recent", {
                model_name: this.props.modelName || null,
                limit: 5,
            });
            this.state.histories = result.histories || [];
        } catch (e) {
            this.state.error = "Could not load import history";
        } finally {
            this.state.loading = false;
        }
    }

    async openHistory(historyId) {
        await this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "import.export.history",
            res_id: historyId,
            view_mode: "form",
            target: "current",
        });
    }

    getStateBadgeClass(state) {
        const map = {
            done: "bg-success",
            rolled_back: "bg-secondary",
            failed: "bg-danger",
            preview: "bg-info",
        };
        return `badge ${map[state] || "bg-secondary"}`;
    }
}

registry.category("systray").add("import_export_history.panel", {
    Component: ImportHistoryPanel,
    isDisplayed: () => true,
}, { sequence: 50 });


export async function recordExport({ rpc, modelName, fileName, format, recordCount, fileData }) {
    try {
        await rpc("/web/dataset/call_kw", {
            model: "import.export.export_history",
            method: "create",
            args: [{
                model_id: false,
                file_name: fileName,
                file_format: format || "csv",
                record_count: recordCount || 0,
                notes: `Exported from ${modelName}`,
            }],
            kwargs: { context: { model_name: modelName } },
        });
    } catch (e) {
        console.warn("[import_export_history] Could not record export:", e);
    }
}
