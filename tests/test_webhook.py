async def test_webhook_rejects_wrong_secret_token(client):
    response = await client.post(
        "/tg/webhook",
        json={"update_id": 1},
        headers={"X-Telegram-Bot-Api-Secret-Token": "wrong"},
    )

    assert response.status_code == 401
