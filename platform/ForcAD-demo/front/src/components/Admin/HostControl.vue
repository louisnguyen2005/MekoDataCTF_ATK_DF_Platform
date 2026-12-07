<template>
    <section class="host">
        <div class="host-head">
            <div>
                <p class="host-kicker">Máy chủ · {{ info.pool || 'pool' }} · {{ info.labs || '' }}</p>
                <h2 class="host-title">Hệ thống bộ cờ</h2>
            </div>
            <div class="host-actions">
                <button
                    class="btn"
                    :class="collectorOn ? 'btn-stop' : 'btn-primary'"
                    :disabled="busy || offline"
                    @click="toggleFlagSystem"
                >
                    <i :class="collectorOn ? 'fas fa-stop' : 'fas fa-flag'" />
                    {{ collectorOn ? 'Dừng bộ cờ' : 'Bật bộ cờ' }}
                </button>
                <button
                    class="btn"
                    :class="{ 'btn-stop': gatewayOn }"
                    :disabled="busy || offline"
                    @click="toggleGateway"
                >
                    <i :class="gatewayOn ? 'fas fa-stop' : 'fas fa-network-wired'" />
                    {{ gatewayOn ? 'Dừng gateway' : 'Thêm gateway trung gian' }}
                </button>
            </div>
        </div>

        <p v-if="error" class="host-error" role="alert">{{ error }}</p>
        <p v-if="info.config_error" class="host-error" role="alert">
            Cấu hình lỗi: {{ info.config_error }} — sửa khoi-dong/cau-hinh.conf
            (xem nhanh: python khoi-dong/meko.py config).
        </p>

        <div v-if="!offline && loaded" class="host-grid">
            <div class="host-cell">
                <small>Dịch vụ cờ</small>
                <b v-if="composeManaged" class="ok">Docker Compose quản lý</b>
                <template v-else>
                    <b :class="servicesOk ? 'ok' : 'bad'">
                        {{ servicesUp }} / {{ servicesTotal }} đang chạy
                    </b>
                    <span v-if="!servicesOk && downList" class="hint">Chưa chạy: {{ downList }}</span>
                </template>
                <span v-if="composeManaged" class="hint">Xem trạng thái chi tiết bằng docker compose ps.</span>
            </div>
            <div class="host-cell">
                <small>Collector</small>
                <b :class="collectorOn ? 'ok' : 'bad'">
                    {{ collectorOn ? 'Đang chạy' : 'Đã dừng' }}
                </b>
                <span v-if="collectorOn" class="hint">PID {{ info.collector.pids.join(', ') }}</span>
            </div>
            <div class="host-cell">
                <small>SSH tới máy chấm</small>
                <b :class="sshClass">{{ sshText }}</b>
                <span class="hint">{{ sshHint }}</span>
            </div>
            <div class="host-cell">
                <small>Thao tác gần nhất</small>
                <b :class="jobClass">{{ jobText }}</b>
                <span v-if="info.job && info.job.message" class="hint">{{ info.job.message }}</span>
            </div>
        </div>

        <div v-if="!offline && loaded" class="recovery">
            <div class="recovery-head">
                <div>
                    <h3>Khôi phục source theo phiên bản</h3>
                    <p>Lịch sử được lưu riêng trên VM đội. Chọn đúng đội và dịch vụ trước khi khôi phục.</p>
                </div>
                <div class="recovery-controls">
                    <label>Đội
                        <select v-model="recoveryTeam" @change="clearVersions">
                            <option v-for="n in 10" :key="n" :value="`team${n}`">team{{ n }}</option>
                        </select>
                    </label>
                    <label>Dịch vụ
                        <select v-model="recoveryGroup" @change="clearVersions">
                            <option value="web">Web</option>
                            <option value="curveball">Curveball</option>
                            <option value="padding_oracle">Padding Oracle</option>
                            <option value="rsa_broadcast">RSA Broadcast</option>
                            <option value="pwnrev">Pwn/Rev</option>
                        </select>
                    </label>
                    <button class="btn" :disabled="recoveryBusy || busy" @click="loadVersions">Tải lịch sử</button>
                    <button class="btn" :disabled="recoveryBusy || busy" @click="takeSnapshot">Lưu bản hiện tại</button>
                </div>
            </div>
            <p v-if="recoveryError" class="host-error" role="alert">{{ recoveryError }}</p>
            <p v-if="recoveryMessage" class="recovery-message">{{ recoveryMessage }}</p>
            <div v-if="recoveryVersions !== null" class="recovery-list">
                <p v-if="!recoveryVersions.length">Chưa có phiên bản. Kiểm tra agent trên VM đội.</p>
                <div v-for="row in recoveryVersions" :key="row.id" class="recovery-row">
                    <span><b>{{ row.id.slice(0, 12) }}</b><small>{{ formatTime(row.at) }} · {{ row.files }} file · {{ Math.round(row.bytes / 1024) }} KiB</small></span>
                    <button class="btn" :disabled="recoveryBusy || busy" @click="restoreVersion(row.id)">Khôi phục</button>
                </div>
            </div>
        </div>

        <details v-if="!offline && gatewayOn && gatewayPorts.length" class="host-log">
            <summary>Cổng gateway trung gian ({{ gatewayPorts.length }} dịch vụ VM)</summary>
            <pre>{{ gatewayPorts.map(p => p.url + '  ->  ' + p.target).join('\n') }}</pre>
        </details>
        <details v-if="!offline && info.collector && info.collector.log.length" class="host-log">
            <summary>Nhật ký collector (15 dòng cuối)</summary>
            <pre>{{ info.collector.log.join('\n') }}</pre>
        </details>
    </section>
</template>

<script>
export default {
    data: function () {
        return {
            info: {},
            loaded: false,
            offline: false,
            error: null,
            sending: false,
            timer: null,
            recoveryTeam: 'team1',
            recoveryGroup: 'web',
            recoveryVersions: null,
            recoveryBusy: false,
            recoveryError: null,
            recoveryMessage: null,
        };
    },

    computed: {
        collectorOn() {
            return !!(this.info.collector && this.info.collector.running);
        },
        gatewayOn() {
            return !!(this.info.gateway && this.info.gateway.running);
        },
        gatewayPorts() {
            return (this.info.gateway && this.info.gateway.ports) || [];
        },
        jobRunning() {
            return !!(this.info.job && this.info.job.state === 'running');
        },
        busy() {
            return this.sending || this.jobRunning;
        },
        serviceStates() {
            return this.info.services || {};
        },
        composeManaged() {
            return this.info.services_managed === 'docker-compose';
        },
        servicesTotal() {
            return Object.keys(this.serviceStates).length;
        },
        servicesUp() {
            return Object.values(this.serviceStates).filter((s) => s === 'running').length;
        },
        servicesOk() {
            return this.servicesTotal > 0 && this.servicesUp === this.servicesTotal;
        },
        downList() {
            return Object.entries(this.serviceStates)
                .filter(([, s]) => s !== 'running')
                .map(([name]) => name)
                .join(', ');
        },
        sshText() {
            const ssh = this.info.ssh || {};
            return ssh.ok === null || ssh.ok === undefined ? 'Đang kiểm tra…' : ssh.ok ? 'OK' : 'Lỗi';
        },
        sshClass() {
            const ssh = this.info.ssh || {};
            return ssh.ok ? 'ok' : ssh.ok === false ? 'bad' : '';
        },
        sshHint() {
            const ssh = this.info.ssh || {};
            if (!ssh.checked_at) return 'Tự kiểm tra mỗi phút';
            const ago = Math.max(0, Math.round(Date.now() / 1000 - ssh.checked_at));
            return (ssh.ok ? '' : ssh.message + ' · ') + `kiểm tra ${ago}s trước`;
        },
        jobText() {
            const job = this.info.job;
            if (!job) return '—';
            const state = { running: 'đang chạy…', done: 'xong', failed: 'lỗi' }[job.state] || job.state;
            return `${job.label}: ${state}`;
        },
        jobClass() {
            const job = this.info.job;
            return !job ? '' : job.state === 'done' ? 'ok' : job.state === 'failed' ? 'bad' : 'warn';
        },
    },

    created: function () {
        this.refresh();
    },

    beforeDestroy: function () {
        clearTimeout(this.timer);
    },

    methods: {
        clearVersions: function () {
            this.recoveryVersions = null;
            this.recoveryError = null;
            this.recoveryMessage = null;
        },
        formatTime: function (value) {
            return value ? new Date(value).toLocaleString('vi-VN') : '—';
        },
        loadVersions: async function () {
            this.recoveryBusy = true;
            this.recoveryError = null;
            try {
                const { data } = await this.$http.get(`/admin/recovery/${this.recoveryTeam}/${this.recoveryGroup}/`);
                this.recoveryVersions = (data.versions || []).slice().reverse();
            } catch (e) {
                this.recoveryError = (e.response && e.response.data && e.response.data.error) || 'Không tải được lịch sử.';
            } finally {
                this.recoveryBusy = false;
            }
        },
        takeSnapshot: async function () {
            this.recoveryBusy = true;
            this.recoveryError = null;
            try {
                await this.$http.post(`/admin/recovery/${this.recoveryTeam}/${this.recoveryGroup}/snapshot/`);
                this.recoveryMessage = 'Đã yêu cầu lưu phiên bản. Chờ tác vụ hoàn tất rồi tải lại lịch sử.';
                this.refresh();
            } catch (e) {
                this.recoveryError = (e.response && e.response.data && e.response.data.error) || 'Không lưu được phiên bản.';
            } finally {
                this.recoveryBusy = false;
            }
        },
        restoreVersion: async function (version) {
            if (!confirm(`Khôi phục ${this.recoveryTeam}/${this.recoveryGroup} về ${version.slice(0, 12)}? Dịch vụ sẽ restart.`)) return;
            this.recoveryBusy = true;
            this.recoveryError = null;
            try {
                await this.$http.post(`/admin/recovery/${this.recoveryTeam}/${this.recoveryGroup}/restore/${version}/`);
                this.recoveryMessage = 'Đã gửi yêu cầu. Theo dõi kết quả tại “Thao tác gần nhất”, sau đó kiểm tra checker.';
                this.refresh();
            } catch (e) {
                this.recoveryError = (e.response && e.response.data && e.response.data.error) || 'Không khôi phục được phiên bản.';
            } finally {
                this.recoveryBusy = false;
            }
        },
        refresh: async function () {
            clearTimeout(this.timer);
            try {
                const { data } = await this.$http.get('/admin/host/status/');
                this.info = data;
                this.offline = false;
                if (this.error && !this.sending) this.error = null;
            } catch (e) {
                const data = e.response && e.response.data;
                this.offline = !!(data && data.offline) || !e.response;
                this.error = (data && data.error) || 'Không lấy được trạng thái cầu nối.';
            } finally {
                this.loaded = true;
                this.timer = setTimeout(this.refresh, this.jobRunning ? 2000 : 5000);
            }
        },
        act: async function (action, question) {
            if (question && !confirm(question)) return;
            this.sending = true;
            this.error = null;
            try {
                await this.$http.post(`/admin/host/${action}/`);
            } catch (e) {
                const data = e.response && e.response.data;
                this.error = (data && data.error) || 'Không gửi được lệnh tới cầu nối.';
            } finally {
                this.sending = false;
                this.refresh();
            }
        },
        toggleFlagSystem: function () {
            // Một nút: chưa chạy -> bật dịch vụ cờ + collector; đang chạy -> dừng collector (giữ Docker/bảng điểm).
            if (this.collectorOn) {
                this.act('collector/stop', 'Dừng bộ cờ? Collector dừng nên checker KHÔNG cắm được cờ; nếu round đang chạy, các đội sẽ bị chấm sập. Bảng điểm vẫn chạy.');
            } else {
                this.act('flag-system/start', 'Bật bộ cờ: khởi động dịch vụ cờ (ticker, celery, bộ nhận cờ…) và collector?');
            }
        },
        toggleGateway: function () {
            // Tunnel SSH mở mỗi dịch vụ VM ra một cổng cục bộ (xem bảng cổng bên dưới).
            if (this.gatewayOn) {
                this.act('gateway/stop', 'Dừng gateway trung gian? Các cổng chuyển tiếp tới dịch vụ VM sẽ đóng.');
            } else {
                this.act('gateway/start', 'Mở gateway trung gian: tunnel SSH qua pool, mỗi dịch vụ VM một cổng cục bộ?');
            }
        },
    },
};
</script>

<style lang="scss" scoped>
.host {
    margin-bottom: 20px;
    background: var(--panel);
    border: 1px solid #2a3344;
    border-radius: 12px;
    overflow: hidden;
}

.host-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    flex-wrap: wrap;
    padding: 14px 20px;
    background: var(--panel-hi);
    border-bottom: 1px solid #2a3344;
}

.host-kicker {
    margin: 0;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--label);
}

.host-title {
    margin: 0;
    font-size: 16px;
    font-weight: 600;
    color: #f1f4fa;
}

.host-actions {
    display: flex;
    gap: 10px;
    flex-wrap: wrap;

    .btn:disabled {
        opacity: 0.5;
        cursor: not-allowed;
    }
}

.btn-stop {
    background: #b45309;
    border-color: #b45309;
    color: #fff;

    &:hover {
        background: #92400e;
        border-color: #92400e;
    }
}

.host-error {
    margin: 0;
    padding: 10px 20px;
    font-size: 13px;
    color: #fecaca;
    background: #2a1719;
    border-bottom: 1px solid #4a2326;
}

.host-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 1px;
    background: var(--line);
}

.host-cell {
    display: flex;
    flex-direction: column;
    gap: 2px;
    min-width: 0;
    padding: 12px 20px;
    background: var(--panel);

    small {
        font-size: 11px;
        font-weight: 600;
        letter-spacing: 0.06em;
        text-transform: uppercase;
        color: var(--label);
    }

    b {
        font-size: 15px;
        font-weight: 600;
        color: #f1f4fa;

        &.ok {
            color: var(--good);
        }

        &.bad {
            color: var(--bad);
        }

        &.warn {
            color: #fbbf24;
        }
    }

    .hint {
        font-size: 12px;
        color: var(--text-dim);
        overflow-wrap: anywhere;
    }
}

.host-log {
    border-top: 1px solid var(--line);

    summary {
        cursor: pointer;
        padding: 9px 20px;
        font-size: 13px;
        color: #c4ccdd;
    }

    pre {
        margin: 0;
        padding: 10px 20px 14px;
        max-height: 260px;
        overflow: auto;
        font: 12px/1.5 var(--mono);
        color: #c4ccdd;
        background: #11161f;
        white-space: pre-wrap;
    }
}

.recovery {
    border-top: 1px solid var(--line);
    padding: 16px 20px;
}
.recovery-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 14px;
    h3 { margin: 0 0 4px; font-size: 15px; color: #f1f4fa; }
    p { margin: 0; font-size: 12px; color: var(--text-dim); }
}
.recovery-controls {
    display: flex;
    align-items: end;
    flex-wrap: wrap;
    gap: 8px;
    label { display: flex; flex-direction: column; gap: 4px; font-size: 11px; color: var(--label); }
    select { min-width: 120px; padding: 7px; color: #f1f4fa; background: #171f2c; border: 1px solid #3a4659; border-radius: 6px; }
}
.recovery-message { margin: 12px 0 0; color: var(--good); font-size: 12px; }
.recovery-list { margin-top: 12px; border-top: 1px solid var(--line); }
.recovery-list > p { color: var(--text-dim); font-size: 12px; }
.recovery-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding: 8px 0;
    border-bottom: 1px solid var(--line);
    span { display: flex; flex-direction: column; gap: 3px; min-width: 0; }
    b { color: #e5ecf7; font: 12px var(--mono); }
    small { color: var(--text-dim); font-size: 11px; }
}

@media (max-width: 900px) {
    .host-grid {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
}
</style>
