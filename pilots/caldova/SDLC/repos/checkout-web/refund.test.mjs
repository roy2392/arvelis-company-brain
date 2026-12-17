import test from 'node:test'
import assert from 'node:assert/strict'
import {refund} from './refund.mjs'

test('retry keeps the original request ID', async () => {
  const seen = []
  const response = await refund(async request => {
    seen.push(request.requestId)
    if (seen.length === 1) throw Object.assign(new Error('lost response'), {code:'TIMEOUT'})
    return 'demo-1'
  }, 'order-42', 500, 'request-a')
  assert.deepEqual(seen, ['request-a', 'request-a'])
  assert.equal(response, 'demo-1')
})

test('a validation error never retries', async () => {
  let calls = 0
  await assert.rejects(refund(async () => {
    calls++
    throw new Error('invalid request')
  }, 'order-42', -5, 'request-a'), /invalid request/)
  assert.equal(calls, 1)
})
