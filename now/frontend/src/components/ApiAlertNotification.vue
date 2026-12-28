<template>
  <button type="button" class="api-alert" :title="message.notificationContent">
    <span class="alert-heading">
      <strong>API 告警</strong>
      <span class="metric">{{ message.alert.metric }}</span>
      <time>{{ message.createTime }}</time>
      <span v-if="message.unread" class="unread-mark" aria-label="未读"></span>
    </span>
    <span class="alert-endpoint">{{ message.alert.endpoint }}</span>
    <span class="alert-values">
      <span>触发值 <b>{{ message.alert.actual }}</b></span>
      <span>阈值 <b>{{ message.alert.threshold }}</b></span>
    </span>
  </button>
</template>

<script setup>
defineProps({ message: { type: Object, required: true } });
</script>

<style scoped>
.api-alert {
  display: grid;
  width: 100%;
  margin: 0 0 12px;
  padding: 16px 20px;
  gap: 10px;
  border: 1px solid var(--finance-line);
  border-inline-start: 4px solid var(--finance-accent);
  border-radius: 12px;
  background: var(--finance-paper);
  color: var(--finance-ink);
  text-align: left;
  cursor: pointer;
  font: inherit;
  font-size: 15px;
  font-variant-numeric: tabular-nums;
  line-height: 1.5;
  box-sizing: border-box;
}
.api-alert:hover { border-color: var(--finance-accent); }
.api-alert:focus-visible { outline: 2px solid var(--finance-accent); outline-offset: 2px; }
.alert-heading,.alert-values,.alert-values span {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.alert-heading strong { font-size: 16px; }
.alert-heading time { margin-inline-start: auto; font-size: 14px; color: var(--finance-muted); }
.metric {
  padding: 2px 8px;
  border-radius: 5px;
  background: var(--finance-soft);
  color: var(--finance-accent);
  font-weight: 650;
  font-size: 13px;
}
.unread-mark {
  background: var(--finance-accent);
  width: 8px;
  height: 8px;
  border-radius: 50%;
}
.alert-endpoint { font: 600 16px/1.4 ui-monospace, monospace; overflow-wrap: anywhere; }
.alert-values {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0;
  padding: 8px 0;
  border-radius: 8px;
  background: var(--finance-soft);
}
.alert-values span { padding: 0 14px; justify-content: space-between; gap: 3px 8px; overflow-wrap: anywhere; }
.alert-values span + span { border-inline-start: 1px solid var(--finance-line); }
.alert-values b { font-size: 19px; }
.alert-values span:first-child b { color: var(--finance-accent); }
@media (max-width: 440px) {
  .api-alert { padding: 13px 15px; }
  .alert-heading time { order: 1; flex-basis: 100%; }
  .unread-mark { margin-inline-start: auto; }
}
</style>
