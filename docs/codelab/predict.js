const exercise = document.querySelector('[data-prediction]')
const button = exercise.querySelector('button')
const output = exercise.querySelector('[role=status]')
let rows = null
async function readRows() {
  if (rows) return rows
  const response = await fetch('../../evidence/challenges/qnx-counter/events.jsonl', {cache:'no-store'})
  if (!response.ok) throw new Error('Could not read the recorded QNX events.')
  const parsed = (await response.text()).trim().split(/\r?\n/).map(s=>JSON.parse(s))
  if (parsed.length !== 8) throw new Error('The expected eight recorded trials are unavailable.')
  rows = parsed
  return rows
}
exercise.addEventListener('submit', async event => {
  event.preventDefault()
  const values = new FormData(exercise)
  const boundary = values.get('boundary'), action = values.get('action')
  button.disabled = true
  try {
    const rows = await readRows()
    const index = rows.findIndex(x=>x.boundary === boundary && x.action === action)
    if (index < 0) throw new Error('This recorded combination is unavailable.')
    const row = rows[index]
    const predicted = Number(values.get('count'))
    const answer = predicted === row.final_count ? 'Your prediction matches.' : 'Compare your prediction with the recorded value.'
    const condition = row.verdict === 'PASS' ? 'The count satisfies the one-effect goal.' : 'The count violates the one-effect goal.'
    output.textContent = answer + ' QNX event '+(index+1)+' ('+row.check+') records final count '+row.final_count+
      '. '+condition+' Caller return '+row.client_rc+', errno '+row.client_errno+'.'
  } catch (error) {
    output.textContent = String(error)+ ' The table below includes the recorded results for offline reading.'
  } finally { button.disabled = false }
})
