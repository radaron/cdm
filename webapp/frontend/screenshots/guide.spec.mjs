import { test, expect } from '@playwright/test'
import { readFile, readdir } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import {
  now,
  users,
  me,
  devices,
  torrents,
  searchResults,
  movies,
  sessions,
  mcpTokens,
  wishlist,
} from './fixtures.mjs'

const docDir = new URL('../../../doc/', import.meta.url)
const imageDir = new URL('images/screenshots/', docDir)
const expectedImages = [
  'login.png',
  'status.png',
  'settings.png',
  'devices.png',
  'devices_token.png',
  'device_setting.png',
  'download.png',
  'download_button.png',
  'tmdb.png',
  'admin.png',
  'admin_password.png',
  'sessions.png',
  'wishlist.png',
  'wishlist_add.png',
]

test.beforeEach(async ({ page }) => {
  const errors = []
  const unexpected = []
  page.on('pageerror', (error) => errors.push(error.message))
  await page.clock.setFixedTime(new Date(now))
  await page.addInitScript(() => localStorage.setItem('language', 'en'))
  let activeSessions = structuredClone(sessions)
  let activeMcpTokens = structuredClone(mcpTokens)

  // Catch every request: API drift or an external dependency must fail the run.
  await page.route('**/*', async (route) => {
    const request = route.request()
    const url = new URL(request.url())
    const path = url.pathname
    const method = request.method()
    if (url.origin !== 'http://127.0.0.1:4173') {
      unexpected.push(`${method} ${url.href}`)
      return route.abort()
    }
    if (path.startsWith('/guide-assets/')) {
      return route.fulfill({
        path: fileURLToPath(
          new URL(`assets/${path.split('/').pop()}`, import.meta.url)
        ),
        contentType: 'image/png',
      })
    }
    if (!path.startsWith('/api/')) return route.continue()
    let json
    if (path === '/api/auth/refresh/' && method === 'POST')
      json = { access_token: 'example-access-token' }
    else if (path === '/api/users/me/' && method === 'GET') json = me
    else if (path === '/api/users/me/mcp-tokens/' && method === 'GET')
      json = { data: activeMcpTokens }
    else if (path === '/api/users/me/mcp-tokens/' && method === 'POST') {
      const created = {
        id: 3,
        name: request.postDataJSON().name,
        prefix: 'cdm_mcp_example3',
        createdAt: now,
        lastUsedAt: null,
      }
      activeMcpTokens.unshift(created)
      return route.fulfill({
        status: 201,
        json: { ...created, token: 'example-mcp-token-shown-once' },
      })
    } else if (
      /^\/api\/users\/me\/mcp-tokens\/\d+\/$/.test(path) &&
      method === 'DELETE'
    ) {
      activeMcpTokens = activeMcpTokens.filter(
        (token) => token.id !== Number(path.split('/')[5])
      )
      json = { message: 'Token revoked' }
    } else if (path === '/api/users/' && method === 'GET')
      json = { data: { users } }
    else if (path === '/api/users/1/' && method === 'PATCH')
      json = { message: 'Password updated' }
    else if (path === '/api/devices/' && method === 'GET')
      json = { data: { devices } }
    else if (/^\/api\/status\/\d+\/$/.test(path) && method === 'GET')
      json = { data: { torrents } }
    else if (path === '/api/download/search/' && method === 'GET')
      json = { data: { torrents: searchResults }, meta: { totalPages: 16 } }
    else if (path === '/api/tmdb/search/' && method === 'GET')
      json = { data: movies, meta: { totalPages: 15 } }
    else if (path === '/api/tmdb/popular/' && method === 'GET')
      json = { data: { movies: [movies[0]], tvs: [movies[1]] } }
    else if (path === '/api/sessions/' && method === 'GET')
      json = { data: { sessions: activeSessions } }
    else if (path.startsWith('/api/sessions/') && method === 'DELETE') {
      activeSessions = activeSessions.filter(
        (s) => s.jti !== path.split('/')[3]
      )
      json = { message: 'Session revoked' }
    } else if (path === '/api/wishlist/' && method === 'GET')
      json = {
        data: wishlist,
        meta: {
          lastScan: { ranAt: '2026-11-27T08:00:00Z', trigger: 'scheduled' },
        },
      }
    else if (path === '/api/wishlist/types/' && method === 'GET')
      json = { data: ['hd_hun', 'hd', 'dvd_hun', 'dvd'] }
    else {
      unexpected.push(`${method} ${path}`)
      return route.fulfill({
        status: 501,
        json: { message: 'Missing screenshot fixture' },
      })
    }
    return route.fulfill({ json })
  })
  // Checks also run when an assertion in the screenshot scenario fails.
  page.__guideErrors = { errors, unexpected }
})

test.afterEach(async ({ page }) => {
  expect(page.__guideErrors.errors, 'browser errors').toEqual([])
  expect(page.__guideErrors.unexpected, 'unmocked requests').toEqual([])
})

async function capture(page, name, clip) {
  await page.evaluate(async () => {
    await document.fonts.ready
    await Promise.all(Array.from(document.images, (img) => img.decode()))
    if (document.activeElement instanceof HTMLElement)
      document.activeElement.blur()
  })
  const bytes = await page.screenshot({
    ...(process.env.SCREENSHOTS_CHECK
      ? {}
      : { path: fileURLToPath(new URL(name, imageDir)) }),
    fullPage: false,
    clip,
    animations: 'disabled',
    caret: 'hide',
  })
  if (process.env.SCREENSHOTS_CHECK) {
    expect(
      bytes.equals(await readFile(new URL(name, imageDir))),
      `${name} differs; run make screenshots`
    ).toBe(true)
  }
}

test('login', async ({ page }) => {
  await page.goto('/login')
  await page.getByLabel('Email').fill('user@example.com')
  await page.getByLabel('Password', { exact: true }).fill('example-password')
  await capture(page, 'login.png')
})

test('status and download filtering', async ({ page }) => {
  await page.goto('/manage/status')
  await expect(
    page.getByRole('tab', { name: 'Living Room (10)', exact: true })
  ).toBeVisible()
  await expect(
    page.getByRole('link', { name: 'Dummy download 10', exact: true })
  ).toBeVisible()
  await capture(page, 'status.png')
  await page.getByPlaceholder('Search active downloads').fill('download 10')
  await expect(
    page.getByRole('button', { name: 'play', exact: true })
  ).toHaveCount(1)
})

test('settings', async ({ page }) => {
  await page.setViewportSize({ width: 1464, height: 1320 })
  await page.goto('/manage/settings')
  await expect(page.locator('input[value="user@example.com"]')).toBeVisible()
  await expect(page.locator('input[value="example-user"]')).toBeVisible()
  await expect(
    page.getByRole('table', { name: 'MCP access tokens' })
  ).toBeVisible()
  await capture(page, 'settings.png')
  await page
    .getByRole('textbox', { name: 'Token name', exact: true })
    .fill('Laptop assistant')
  await page.getByRole('button', { name: 'Generate', exact: true }).click()
  const dialog = page.getByRole('dialog')
  await expect(dialog.getByLabel('Bearer token')).toHaveValue(
    'example-mcp-token-shown-once'
  )
  await dialog.getByRole('button', { name: 'Copy token' }).click()
  await expect
    .poll(() => page.evaluate(() => navigator.clipboard.readText()))
    .toBe('example-mcp-token-shown-once')
  await dialog.getByRole('button', { name: 'Hide token' }).click()
  await expect(dialog).not.toBeVisible()
  page.once('dialog', (confirmation) => confirmation.accept())
  await page
    .getByRole('button', { name: 'Revoke Laptop assistant', exact: true })
    .click()
  await expect(page.getByRole('row', { name: /Laptop assistant/ })).toHaveCount(
    0
  )
})

test('devices, token copy and settings dialog', async ({ page }) => {
  await page.goto('/manage/device')
  await expect(page.getByText('Living Room', { exact: true })).toBeVisible()
  await capture(page, 'devices.png')
  await page.getByTestId('ContentCopyIcon').first().click()
  await expect(page.getByRole('alert')).toContainText(
    'Token copied to clipboard.'
  )
  await capture(page, 'devices_token.png')
  await page.getByRole('alert').getByRole('button', { name: 'Close' }).click()
  await page.getByRole('main').getByTestId('SettingsIcon').first().click()
  await expect(page.getByRole('dialog')).toBeVisible()
  await expect(
    page.getByRole('dialog').locator('input[value="/movies"]')
  ).toBeVisible()
  await capture(page, 'device_setting.png')
})

test('download search and device menu', async ({ page }) => {
  await page.goto(
    '/manage/download?pattern=Harry+potter&searchCategory=all_own&searchWhere=name&page=1'
  )
  const button = page
    .getByRole('button', { name: 'Download', exact: true })
    .first()
  await expect(button).toBeVisible()
  await capture(page, 'download.png')
  const b = await button.boundingBox()
  await button.click()
  const menu = page.getByRole('menu')
  await expect(menu.getByRole('menuitem', { name: 'Laptop' })).toBeDisabled()
  // Grow scales the menu while opening; measure only after it settles.
  await expect(menu.locator('..')).toHaveCSS('transform', 'none')
  const m = await menu.boundingBox()
  await capture(page, 'download_button.png', {
    x: Math.floor(Math.min(b.x, m.x) - 16),
    y: Math.floor(b.y - 16),
    width: Math.ceil(
      Math.max(b.x + b.width, m.x + m.width) - Math.min(b.x, m.x) + 32
    ),
    height: Math.ceil(m.y + m.height - b.y + 32),
  })
})

test('TMDB search and wishlist dialog', async ({ page }) => {
  await page.goto('/manage/tmdb?pattern=Star+wars&page=1')
  await expect(
    page.getByRole('link', { name: 'Star Wars (1977)', exact: true })
  ).toBeVisible()
  await capture(page, 'tmdb.png')
  await page
    .getByRole('button', { name: 'Add to wishlist', exact: true })
    .click()
  await expect(
    page.getByRole('dialog').getByText('HD_HUN', { exact: true })
  ).toBeVisible()
  await capture(page, 'wishlist_add.png')
})

test('wishlist', async ({ page }) => {
  await page.goto('/manage/wishlist')
  await expect(
    page.getByRole('cell', { name: 'The Empire Strikes Back', exact: true })
  ).toBeVisible()
  await expect(page.getByText(/Last availability check:/)).toContainText(
    'scheduled'
  )
  await capture(page, 'wishlist.png')
})

test('admin password change and session revocation', async ({ page }) => {
  await page.goto('/manage/admin')
  await expect(
    page.getByRole('heading', { name: 'Active Sessions', exact: true })
  ).toBeVisible()
  await expect(
    page.getByRole('button', { name: 'Revoke', exact: true })
  ).toHaveCount(3)
  await capture(page, 'admin.png')
  const form = page.locator('form').filter({
    has: page.getByRole('heading', {
      name: 'Change User Password',
      exact: true,
    }),
  })
  await form
    .getByPlaceholder('New Password', { exact: true })
    .fill('example-new-password')
  await form
    .getByPlaceholder('Confirm Password', { exact: true })
    .fill('different-password')
  await expect(
    form.getByRole('button', { name: 'Set User Password' })
  ).toBeDisabled()
  await form
    .getByPlaceholder('Confirm Password', { exact: true })
    .fill('example-new-password')
  await expect(
    form.getByRole('button', { name: 'Set User Password' })
  ).toBeEnabled()
  await form.scrollIntoViewIfNeeded()
  await capture(page, 'admin_password.png', await form.boundingBox())
  const request = page.waitForRequest(
    (r) => r.method() === 'PATCH' && r.url().endsWith('/api/users/1/')
  )
  await form.getByRole('button', { name: 'Set User Password' }).click()
  expect((await request).postDataJSON()).toEqual({
    password: 'example-new-password',
  })
  await expect(page.getByRole('alert')).toContainText(
    'User password updated successfully.'
  )
  await page.getByRole('alert').getByRole('button', { name: 'Close' }).click()
  const sessionSection = page
    .getByRole('heading', { name: 'Active Sessions', exact: true })
    .locator('..')
  await sessionSection.scrollIntoViewIfNeeded()
  await capture(page, 'sessions.png', await sessionSection.boundingBox())
  await page
    .getByRole('button', { name: 'Revoke', exact: true })
    .first()
    .click()
  await expect(
    page.getByRole('button', { name: 'Revoke', exact: true })
  ).toHaveCount(2)
  await expect(page.getByRole('alert')).toContainText(
    'Session revoked successfully.'
  )
})

test('every guide screenshot is covered', async () => {
  const guide = await readFile(new URL('USAGE.md', docDir), 'utf8')
  const linked = [...guide.matchAll(/images\/screenshots\/([^\s)]+)/g)].map(
    (m) => m[1]
  )
  expect([...new Set(linked)].sort()).toEqual([...expectedImages].sort())
  expect(
    (await readdir(imageDir)).filter((p) => p.endsWith('.png')).sort()
  ).toEqual([...expectedImages].sort())
})
