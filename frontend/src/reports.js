export function exportIncidentCsv(incidents) {
  const fields = ['id', 'category', 'severity', 'status', 'confidence', 'location', 'created_at']
  const safeCell = (value) => {
    const text = String(value ?? '').replace(/^[=+\-@]/, "'$&")
    return `"${text.replaceAll('"', '""')}"`
  }
  const rows = [fields, ...incidents.map((incident) => fields.map((field) => incident[field]))]
  const csv = rows.map((row) => row.map(safeCell).join(',')).join('\r\n')
  const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url
  link.download = 'campusshield-incidents.csv'
  link.click()
  URL.revokeObjectURL(url)
}
