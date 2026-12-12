"""Self-contained styles for the executive QA report."""

REPORT_STYLES = """
:root {
  color-scheme: light;
  --ink: #17283f;
  --muted: #66758a;
  --line: #dce4ee;
  --canvas: #f3f6fa;
  --surface: #fff;
  --navy: #142a45;
  --blue: #2868b2;
  --green: #16794b;
  --red: #b83232;
  --amber: #98600b;
  --shadow: 0 12px 34px rgb(20 42 69 / 6%);
  font-family: Inter, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  font-synthesis: none;
  text-rendering: optimizeLegibility;
}
* {
  box-sizing: border-box;
}
body {
  margin: 0;
  background: var(--canvas);
  color: var(--ink);
  font-size: 14px;
  line-height: 1.55;
  -webkit-font-smoothing: antialiased;
}
.container {
  width: min(1480px, 100%);
  margin: 0 auto;
  padding: 36px 40px 24px;
}
.header, .section, .folder-group, .file-group {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 16px;
  box-shadow: var(--shadow);
}
.header {
  padding: 30px 34px;
  border-top: 4px solid var(--blue);
}
.eyebrow {
  color: var(--blue);
  font-size: 11px;
  font-weight: 750;
  letter-spacing: .12em;
  text-transform: uppercase;
}
.header h1 {
  margin: 8px 0 5px;
  color: var(--navy);
  font-size: clamp(26px, 3vw, 36px);
  line-height: 1.18;
  letter-spacing: -.035em;
}
.subtitle {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 9px;
  margin: 10px 0 0;
  color: var(--muted);
  font-size: 12px;
}
.header-meta {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin-top: 24px;
}
.meta-card, .card {
  min-width: 0;
  padding: 16px 17px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: #fbfcfe;
}
.meta-card span, .card span {
  display: block;
  color: var(--muted);
  font-size: 10px;
  font-weight: 750;
  letter-spacing: .08em;
  text-transform: uppercase;
}
.meta-card strong {
  display: block;
  margin-top: 7px;
  color: var(--ink);
  font-size: 12px;
  font-weight: 650;
  overflow-wrap: anywhere;
}
.cards {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin-top: 18px;
}
.card strong {
  display: block;
  margin-top: 5px;
  color: var(--navy);
  font-size: clamp(22px, 2vw, 29px);
  font-variant-numeric: tabular-nums;
  line-height: 1.2;
  overflow-wrap: anywhere;
}
.green, .good {
  color: var(--green);
}
.red, .bad {
  color: var(--red);
}
.orange, .warn {
  color: var(--amber);
}
.pill {
  display: inline-flex;
  align-items: center;
  padding: 5px 10px;
  border-radius: 999px;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: .04em;
}
.pill.passed {
  color: #11613d;
  background: #e3f5eb;
}
.pill.failed {
  color: #982929;
  background: #fbe8e8;
}
.section {
  margin-top: 18px;
  padding: 24px 26px;
}
.section h2 {
  margin: 0 0 17px;
  color: var(--navy);
  font-size: 14px;
  font-weight: 800;
  letter-spacing: .07em;
}
.section h3, .details-section-title {
  margin: 0 0 12px;
  color: #42536b;
  font-size: 12px;
  font-weight: 750;
}
#test-type-summary .grid2 {
  grid-template-columns: minmax(0, .75fr) minmax(0, 1.25fr);
}
#test-type-summary .table-scroll th, #test-type-summary .table-scroll td {
  padding-right: 6px;
  padding-left: 6px;
  font-size: 9px;
}
#test-type-summary .table-scroll th {
  font-size: 8px;
}
.grid2 {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 24px;
  align-items: start;
}
.quality-card {
  display: flex;
  min-height: 112px;
  flex-wrap: wrap;
  align-content: center;
  align-items: baseline;
  gap: 8px 12px;
  padding: 19px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: #fbfcfe;
}
.quality-card > strong {
  color: var(--navy);
  font-size: 32px;
  font-variant-numeric: tabular-nums;
  line-height: 1;
}
.quality-card > span {
  color: var(--muted);
  font-size: 12px;
}
.quality-card .subnote {
  flex-basis: 100%;
  margin: 4px 0 0;
}
.outcome-row, .category-bar-row {
  display: grid;
  grid-template-columns: minmax(90px, 130px) minmax(80px, 1fr) 52px;
  gap: 12px;
  align-items: center;
  padding: 7px 0;
  font-size: 12px;
}
.category-bar-label {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.category-bar-row b, .outcome-row b {
  text-align: right;
  font-variant-numeric: tabular-nums;
}
.bar {
  height: 9px;
  overflow: hidden;
  border-radius: 999px;
  background: #e8edf3;
}
.bar i {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: var(--blue);
}
.bar i.passed {
  background: var(--green);
}
.bar i.failed, .bar i.error, .bar i.xpassed {
  background: var(--red);
}
.bar i.skipped, .bar i.xfailed {
  background: #d79b34;
}
.category-bar-row .bar i {
  background: #536f98;
}
.toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  margin: 18px 0 12px;
}
.toolbar input, .toolbar select, .button {
  min-height: 40px;
  border: 1px solid #cbd6e3;
  border-radius: 9px;
  background: #fff;
  color: var(--ink);
  font: inherit;
  font-size: 12px;
}
.toolbar input, .toolbar select {
  padding: 0 12px;
}
.toolbar input {
  min-width: min(330px, 100%);
  flex: 1;
}
.button {
  padding: 8px 13px;
  font-weight: 700;
  cursor: pointer;
}
.button:hover {
  border-color: #8ca4c1;
  background: #f7f9fc;
}
.button.primary {
  border-color: var(--navy);
  background: var(--navy);
  color: #fff;
}
.folder-group, .file-group {
  margin: 10px 0;
  overflow: hidden;
  box-shadow: none;
}
.folder-summary, .file-summary {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
  padding: 15px 17px;
  background: #f8fafc;
  border-bottom: 1px solid var(--line);
  cursor: pointer;
  list-style: none;
}
.folder-summary::-webkit-details-marker, .file-summary::-webkit-details-marker {
  display: none;
}
.folder-summary strong, .file-summary strong {
  color: var(--ink);
  font-size: 12px;
}
.folder-summary small, .file-summary small {
  display: block;
  margin-top: 3px;
  color: var(--muted);
  font-size: 10px;
  overflow-wrap: anywhere;
}
.folder-files {
  padding: 0 12px 10px;
}
.file-group {
  border-radius: 10px;
}
.file-summary {
  background: #fff;
  padding: 12px 14px;
}
.file-stats {
  display: flex;
  flex-wrap: wrap;
  gap: 7px 12px;
  color: var(--muted);
  font-size: 10px;
}
.good, .bad, .warn {
  font-weight: 750;
}
.status {
  display: inline-flex;
  padding: 4px 8px;
  border-radius: 999px;
  font-size: 9px;
  font-weight: 800;
  letter-spacing: .035em;
  white-space: nowrap;
}
.status-passed {
  color: #11613d;
  background: #e3f5eb;
}
.status-failed, .status-error, .status-xpassed {
  color: #982929;
  background: #fbe8e8;
}
.status-skipped, .status-xfailed {
  color: #536174;
  background: #edf1f5;
}
.status-unknown {
  color: #475569;
  background: #e2e8f0;
}
.table-scroll {
  overflow: auto;
  border: 1px solid var(--line);
  border-radius: 10px;
}
table {
  width: 100%;
  border-collapse: collapse;
}
th, td {
  padding: 11px 12px;
  border-bottom: 1px solid #e9eef4;
  text-align: left;
  vertical-align: top;
  font-size: 11px;
}
th {
  background: #f6f8fb;
  color: #526178;
  font-size: 9px;
  font-weight: 800;
  letter-spacing: .07em;
  text-transform: uppercase;
  white-space: nowrap;
}
tbody tr:last-child td {
  border-bottom: 0;
}
tbody tr:hover {
  background: #fafbfd;
}
tr[hidden] {
  display: none;
}
.failure-text {
  max-height: 260px;
  margin: 0;
  overflow: auto;
  padding: 12px;
  border-radius: 8px;
  background: #17283f;
  color: #e1eaf5;
  font: 10px/1.55 ui-monospace, SFMono-Regular, Consolas, monospace;
  white-space: pre-wrap;
  word-break: break-word;
}
details.technical {
  margin-top: 10px;
  padding: 13px 15px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: #fbfcfe;
}
details.technical summary {
  color: #33445d;
  font-size: 12px;
  font-weight: 750;
  cursor: pointer;
}
.subnote {
  margin: 9px 0;
  color: var(--muted);
  font-size: 11px;
}
footer {
  padding: 24px 10px 8px;
  color: var(--muted);
  font-size: 10px;
  text-align: center;
}
@media (max-width: 900px) {
  .container {
  padding: 24px;
}
  .header-meta {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}
  .grid2 {
  gap: 16px;
}
}
@media (max-width: 650px) {
  .container {
  padding: 12px;
}
  .header {
  padding: 21px;
}
  .section {
  padding: 18px 16px;
}
  .header-meta, .grid2 {
  grid-template-columns: 1fr;
}
#test-type-summary .grid2 {
  grid-template-columns: 1fr;
}
  .cards {
  grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
}
  .folder-summary, .file-summary {
  align-items: flex-start;
    flex-direction: column;
    gap: 8px;
}
  .outcome-row, .category-bar-row {
  grid-template-columns: 90px minmax(50px, 1fr) 40px;
    gap: 8px;
}
  .toolbar select {
  flex: 1;
}
  .section h2 {
  font-size: 13px;
}
}
@media print {
  body {
  background: #fff;
}
  .container {
  width: 100%;
    padding: 0;
}
  .header, .section, .folder-group, .file-group {
  box-shadow: none;
    break-inside: avoid;
}
  .toolbar, .button {
  display: none;
}
  .folder-group, .file-group {
  break-inside: auto;
}
  details {
  break-inside: avoid;
}
}
"""
