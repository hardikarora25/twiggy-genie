import { chromium } from 'playwright'
import { randomUUID } from 'node:crypto'
import assert from 'node:assert/strict'

const web = process.env.TWIGGY_TEST_WEB_BASE
if (!web || !/^http:\/\/127\.0\.0\.1:\d+$/.test(web)) throw new Error('Use the isolated loopback test frontend')
const browser = await chromium.launch({
  headless: true,
  executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  args: ['--no-sandbox'],
})
const email = `twiggy-ui-${randomUUID()}@example.com`
const password = randomUUID() + 'Aa1!'
const fixedTime = process.env.TWIGGY_TEST_WEB_CLOCK

async function setup(page) {
  if (fixedTime) await page.clock.setFixedTime(new Date(fixedTime))
  await page.goto(web)
}

try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
  await setup(page)
  await page.getByLabel('Email address').fill(email)
  await page.getByLabel('Password').fill(password)
  await page.getByLabel('Delivery address').fill('Local test address')
  await page.getByLabel('Allergies').fill('peanut')
  await page.getByRole('button', { name: 'Create account' }).click()
  await page.getByText('Restaurants in Bengaluru').waitFor({ timeout: 15000 }).catch(async (error) => {
    console.error('Signup page:', (await page.locator('body').innerText()).slice(0, 1000))
    throw error
  })
  await page.locator('.rest-card').first().waitFor({ timeout: 15000 })
  await page.getByRole('button', { name: 'Log out' }).click()
  await page.getByRole('tab', { name: 'Log in' }).click()
  await page.getByLabel('Email address').fill(email)
  await page.getByLabel('Password').fill(password)
  await page.locator('form').getByRole('button', { name: 'Log in' }).click()
  await page.getByText('Restaurants in Bengaluru').waitFor({ timeout: 15000 })

  if (fixedTime) {
    await page.getByText(/city estimate/).first().waitFor()
    await page.getByRole('button', { name: 'Under ₹300' }).click()
    await page.getByRole('button', { name: 'View menu' }).first().click()
    await page.getByRole('heading', { name: 'Test Kitchen' }).waitFor()
    await page.locator('.dish-item-card').first().waitFor()
    await page.getByRole('button', { name: 'Preferences' }).click()
    await page.getByLabel('Budget (₹)').fill('450')
    await page.context().grantPermissions(['geolocation'], { origin: web })
    await page.context().setGeolocation({ latitude: 12.03, longitude: 77.04 })
    await page.getByRole('button', { name: 'Use current location' }).click()
    await page.getByText(/Device location added/).waitFor()
    assert.equal(await page.getByLabel('Latitude').inputValue(), '12.03')
    assert.equal(await page.getByLabel('Longitude').inputValue(), '77.04')
    await page.getByRole('button', { name: 'Use city estimate' }).click()
    assert.equal(await page.getByLabel('Latitude').inputValue(), '')
    await page.getByRole('button', { name: 'Use current location' }).click()
    await page.getByText(/Device location added/).waitFor()
    await page.getByLabel('Address', { exact: true }).fill('Updated demo address')
    assert.equal(await page.getByLabel('Latitude').inputValue(), '')
    assert.equal(await page.getByLabel('Longitude').inputValue(), '')
    await page.getByLabel('Latitude').fill('12.03')
    await page.getByLabel('Longitude').fill('77.04')
    const profileResponse = page.waitForResponse(r => r.url().endsWith('/api/profile') && r.request().method() === 'PUT')
    await page.getByRole('button', { name: 'Save preferences' }).click()
    const savedProfile = await (await profileResponse).json()
    assert.equal(savedProfile.delivery_lat, 12.03)
    assert.equal(savedProfile.delivery_lng, 77.04)
    await page.getByText('Preferences saved.', { exact: true }).waitFor()
  }
  await page.getByRole('button', { name: 'Genie chat' }).click()
  await page.getByLabel('Message Genie').fill('Suggest one available vegetarian dish under ₹500. Search restaurants and check the menu.')
  await page.getByRole('button', { name: 'Send message' }).click()
  const card = page.locator('.dish-card').first()
  await card.waitFor({ timeout: 85000 })
  await card.getByRole('button', { name: /Ask Genie to add/ }).click()
  await page.locator('.preview-card').waitFor({ timeout: 85000 })
  await page.getByText('Your cart').waitFor()
  if ((await page.locator('.cart-line').count()) < 1) throw new Error('Live cart did not update')
  const orderCount = await page.evaluate(async () => {
    const response = await fetch('/api/orders', { headers: { Authorization: 'Bearer ' + sessionStorage.getItem('twiggy_token') } })
    if (!response.ok) throw new Error('Order history unavailable')
    return (await response.json()).length
  })
  assert.equal(orderCount, 0, 'Order appeared before approval')
  if (fixedTime) {
    await page.locator('.preview-card').getByText(/address estimate/).waitFor()
    await page.reload()
    await page.getByRole('button', { name: 'Genie chat' }).click()
    await page.locator('.preview-card').waitFor()
    await page.locator('.cart-line').first().waitFor()
  }
  await page.getByRole('button', { name: /Yes, place order/ }).click()
  await page.getByText(/PLACED ·/).waitFor({ timeout: 85000 })
  await page.getByRole('button', { name: /My orders/ }).click()
  await page.locator('.order-card').first().waitFor()
  console.log('Desktop signup, login, discover, chat, recommendation, cart, preview and approved order passed.')

  const mobile = await browser.newPage({ viewport: { width: 390, height: 844 }, isMobile: true, deviceScaleFactor: 2 })
  await setup(mobile)
  await mobile.getByRole('tab', { name: 'Log in' }).click()
  await mobile.getByLabel('Email address').fill(email)
  await mobile.getByLabel('Password').fill(password)
  await mobile.locator('form').getByRole('button', { name: 'Log in' }).click()
  await mobile.getByRole('button', { name: 'Open cart' }).waitFor({ timeout: 10000 }).catch(async (error) => {
    console.error('Mobile page:', (await mobile.locator('body').innerText()).slice(-900))
    throw error
  })
  await mobile.getByRole('button', { name: 'Open cart' }).click()
  await mobile.locator('.drawer-sheet.right .cart-head').waitFor()
  await mobile.getByRole('button', { name: 'Close cart' }).last().click()
  await mobile.getByRole('button', { name: 'Open menu' }).click()
  await mobile.locator('.drawer-sheet.left').getByRole('button', { name: /My orders/ }).click()
  await mobile.locator('.order-card').first().waitFor()
  const overflow = await mobile.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 2)
  if (overflow) throw new Error('Mobile layout overflows the viewport')
  console.log('Mobile menu, cart, order history and viewport width passed.')

  if (fixedTime) {
    await page.route('**/api/orders', route => route.abort())
    const failed = page.waitForEvent('requestfailed', request => request.url().endsWith('/api/orders'))
    await page.getByRole('button', { name: /My orders/ }).click()
    await failed
    await page.getByRole('alert').first().waitFor()
    await page.unroute('**/api/orders')
    const revoked = await page.evaluate(async () => (await fetch('/api/auth/logout', {
      method: 'POST', headers: { Authorization: 'Bearer ' + sessionStorage.getItem('twiggy_token') },
    })).status)
    assert.equal(revoked, 204)
    await page.getByRole('button', { name: 'Genie chat' }).click()
    await page.getByLabel('Message Genie').fill('show my cart')
    await page.getByRole('button', { name: 'Send message' }).click()
    await page.getByText('Your session expired. Please sign in again.').waitFor()
    assert.equal(await page.evaluate(() => sessionStorage.getItem('twiggy_token')), null)
    await page.reload()
    await page.getByRole('tab', { name: 'Log in' }).waitFor()
    console.log('Discover filters, profile save, preview refresh, network error and expired session passed.')
  }
} finally {
  await browser.close()
}
