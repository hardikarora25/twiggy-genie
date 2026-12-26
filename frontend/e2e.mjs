import { chromium } from 'playwright'
import { randomUUID } from 'node:crypto'

const web = process.env.TWIGGY_TEST_WEB_BASE
if (!web || !/^http:\/\/127\.0\.0\.1:\d+$/.test(web)) throw new Error('Use the isolated loopback test frontend')
const browser = await chromium.launch({
  headless: true,
  executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  args: ['--no-sandbox'],
})
const email = `twiggy-ui-${randomUUID()}@example.com`
const password = randomUUID() + 'Aa1!'

async function setup(page) {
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

  await page.getByRole('button', { name: 'Genie chat' }).click()
  await page.getByLabel('Message Genie').fill('Suggest one available vegetarian dish under ₹500. Search restaurants and check the menu.')
  await page.getByRole('button', { name: 'Send message' }).click()
  const card = page.locator('.dish-card').first()
  await card.waitFor({ timeout: 85000 })
  await card.getByRole('button', { name: /Ask Genie to add/ }).click()
  await page.locator('.preview-card').waitFor({ timeout: 85000 })
  await page.getByText('Your cart').waitFor()
  if ((await page.locator('.cart-line').count()) < 1) throw new Error('Live cart did not update')
  const noOrders = await page.locator('.order-card').count()
  if (noOrders) throw new Error('Order appeared before approval')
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
} finally {
  await browser.close()
}
