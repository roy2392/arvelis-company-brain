// Synthetic transport. No network connection.
export async function refund(send, order, cents, requestId) {
  const request = Object.freeze({order, cents, requestId})
  try {
    return await send(request)
  } catch (error) {
    if (error.code !== "TIMEOUT") throw error
    return send(request)
  }
}
