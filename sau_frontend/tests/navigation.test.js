import test from 'node:test'
import assert from 'node:assert/strict'

import { buildModules, DEFAULT_ROUTE } from '../src/config/navigation.js'

test('default route opens the workbench', () => {
  assert.equal(DEFAULT_ROUTE, '/promotion/summary/overview')
})

test('six modules follow user goals instead of platform implementation names', () => {
  const modules = buildModules({ path: '/promotion/summary/overview' })
  assert.deepEqual(modules.map((item) => item.title), [
    '工作台',
    '内容中心',
    '发布中心',
    '运营中心',
    '执行与自动化',
    '系统管理'
  ])
  assert.equal(modules.find((item) => item.id === 'workbench').active, true)
})

test('workbench always opens the single summary overview', () => {
  const modules = buildModules({ path: '/promotion/douyin/campaign', lastChannel: 'douyin' })
  assert.equal(modules.find((item) => item.id === 'workbench').to, '/promotion/summary/overview')
  assert.equal(modules.find((item) => item.id === 'workbench').active, false)
})

test('content and publishing preserve the current library and channel', () => {
  const content = buildModules({ path: '/creatives/image', lastChannel: 'douyin' })
  assert.equal(content.find((item) => item.id === 'content').to, '/creatives/image')
  assert.equal(content.find((item) => item.id === 'content').active, true)

  const publishing = buildModules({ path: '/promotion/weibo/campaign', lastChannel: 'weibo' })
  assert.equal(publishing.find((item) => item.id === 'publishing').active, true)
  assert.equal(publishing.find((item) => item.id === 'publishing').to, '/promotion/weibo/campaign')
  assert.equal(publishing.find((item) => item.id === 'workbench').active, false)
})

test('operations covers inbox, capture and kol without losing capture platform', () => {
  const capture = buildModules({ path: '/tools/capture/xiaohongshu', capturePlatform: 'xiaohongshu' })
  assert.equal(capture.find((item) => item.id === 'operations').active, true)
  assert.equal(capture.find((item) => item.id === 'operations').to, '/tools/capture/xiaohongshu')

  const kol = buildModules({ path: '/tools/kol/xiaohongshu', capturePlatform: 'xiaohongshu' })
  assert.equal(kol.find((item) => item.id === 'operations').active, true)
  assert.equal(kol.find((item) => item.id === 'operations').to, '/tools/capture/xiaohongshu')

  const inbox = buildModules({ path: '/tools/inbox' })
  assert.equal(inbox.find((item) => item.id === 'operations').active, true)
})

test('jobs and sync schedules belong to execution, account settings belong to system', () => {
  for (const path of ['/management/jobs', '/schedules']) {
    const modules = buildModules({ path })
    assert.equal(modules.find((item) => item.id === 'execution').active, true)
    assert.equal(modules.find((item) => item.id === 'system').active, false)
  }

  const modules = buildModules({ path: '/management/accounts' })
  assert.equal(modules.find((item) => item.id === 'system').active, true)
  assert.equal(modules.find((item) => item.id === 'execution').active, false)
})
