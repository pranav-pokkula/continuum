import { expect, test } from '@playwright/test'

test('release passport links verified findings to the measured row and exports the decision', async ({page})=>{
  await page.goto('/?view=passport&case=industrial')
  await expect(page.getByRole('heading',{name:'Release Passport',exact:true})).toBeVisible()
  await expect(page.locator('.passport-seal')).toContainText('PASS')
  await expect(page.locator('.passport-facts')).toContainText('Recorded QNX execution')
  await page.getByRole('group',{name:'Passport details'}).getByRole('button',{name:'Recovery policy'}).click()
  await page.getByRole('button',{name:'Inspect recorded event 21'}).click()
  await expect(page.getByLabel('Raw observation')).toContainText('schema_unsupported')
  expect(await page.getByRole('link',{name:'Open report'}).getAttribute('href')).toContain('industrial/index.html')
  const download=page.waitForEvent('download')
  await page.getByRole('button',{name:'Download JSON'}).click()
  const stream=await (await download).createReadStream()
  const chunks: Buffer[]=[]
  for await(const chunk of stream!) chunks.push(chunk as Buffer)
  expect(JSON.parse(Buffer.concat(chunks).toString())).toMatchObject({verdict:'PASS',approved:true,kind:'release'})
  await page.getByLabel('Passport case').selectOption('industrial-unobserved')
  await expect(page.locator('.passport-seal')).toContainText('INCONCLUSIVE')
  await expect(page.getByRole('main')).toContainText('No observed events are attached.')
})

test('guided review visits distinct verified workflows and the counter gate fails closed', async({page})=>{
  await page.goto('/')
  await page.getByRole('button',{name:/Read the release gate/}).click()
  await expect(page.locator('.guide-rail')).toContainText('1 of 4')
  await page.getByLabel('Passport case').selectOption('counter-blind')
  await expect(page.locator('.passport-seal')).toContainText('FAIL')
  await expect(page.locator('.passport-seal')).toContainText('blocked')
  await page.getByRole('button',{name:'Next step'}).click()
  await expect(page.getByRole('heading',{name:'Recovery blind spot',exact:true})).toBeVisible()
  await page.getByRole('button',{name:'Next step'}).click()
  await expect(page.getByRole('heading',{name:'Recovery lab',exact:true})).toBeVisible()
  await page.getByRole('button',{name:'Next step'}).click()
  await expect(page.getByRole('heading',{name:'Evidence',exact:true})).toBeVisible()
  await expect(page.getByLabel('Evidence source')).toHaveValue('qnx-industrial')
  await page.getByRole('button',{name:'Finish review'}).click()
  await expect(page.getByRole('heading',{name:'Guided review',exact:true})).toBeVisible()
})

test('tutorial reveals trusted recorded effects, then opens the inspected counter passport',async({page})=>{
  await page.goto('/docs/codelab/counter.html')
  await page.getByLabel('Writer exits').selectOption('after')
  await page.getByLabel('Recovery choice').selectOption('retry')
  await page.getByLabel('Predicted final count').selectOption('1')
  await page.getByRole('button',{name:'Reveal recorded event'}).click()
  await expect(page.getByRole('status')).toContainText('after.retry) records final count 2')
  await page.getByLabel('Recovery choice').selectOption('receipt')
  await page.getByRole('button',{name:'Reveal recorded event'}).click()
  await expect(page.getByRole('status')).toContainText('Your prediction matches.')
  await page.getByRole('link',{name:'the counter inspection passport'}).click()
  await expect(page.getByLabel('Passport case')).toHaveValue('counter')
  await expect(page.locator('.passport-seal')).toContainText('PASS')
})

test('schema inspection and Git recovery expose their original observations', async ({page}) => {
  await page.goto('/?view=passport&case=industrial-pair')
  for (const [id, title, count, field] of [
    ['industrial-pair', 'Industrial schema inspection', 6, 'checkpoint_exit'],
    ['git-pick', 'Git conflict recovery', 2, 'stages']
  ] as const) {
    await page.getByLabel('Passport case').selectOption(id)
    await expect(page.getByRole('heading', {name:title, exact:true})).toBeVisible()
    await expect(page.locator('.passport-seal')).toContainText('PASS')
    await page.getByRole('group', {name:'Passport details'}).getByRole('button', {name:'Evidence'}).click()
    await expect(page.getByLabel('Passport evidence event').locator('option:not([value=""])')).toHaveCount(count)
    await page.getByLabel('Passport evidence event').selectOption('0')
    await expect(page.getByLabel('Raw observation')).toContainText(field)
  }
})
