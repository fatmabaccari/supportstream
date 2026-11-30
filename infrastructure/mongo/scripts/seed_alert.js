db.alerts.insertOne({
  alert_id: "test-spike-001",
  type: "volume_spike",
  severity: "high",
  message: "Volume de tickets 3x supérieur à la référence",
  window_start: new Date(Date.now() - 15 * 60 * 1000),
  window_end: new Date(),
  ticket_count: 150,
  baseline: 40,
  created_at: new Date()
});
