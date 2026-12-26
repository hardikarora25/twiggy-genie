import { chromium } from 'playwright'
const browser=await chromium.launch({headless:true,executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--no-sandbox']})
try {
 const page=await browser.newPage({viewport:{width:390,height:844},isMobile:true})
 await page.goto('http://127.0.0.1:5173/')
 await page.getByRole('button',{name:'Log in',exact:true}).click()
 await page.getByLabel('Email address').fill('nonexistent-twiggy-browser@example.com')
 await page.getByLabel('Password').fill('wrong-password')
 await page.locator('form').getByRole('button',{name:'Log in'}).click()
 await page.getByRole('alert').waitFor({timeout:15000})
 const text=await page.getByRole('alert').innerText()
 if(!text.includes('Invalid email or password')) throw new Error(`Unexpected error UI: ${text}`)
 console.log('Invalid login displays a friendly error on mobile.')
} finally {await browser.close()}
