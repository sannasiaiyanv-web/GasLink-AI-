import json
from channels.generic.websocket import AsyncWebsocketConsumer


class OrderStatusConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        user = self.scope["user"]

        if user.is_anonymous:
            await self.close()
            return

        self.group_name = f"orders_user_{user.id}"

        await self.channel_layer.group_add(
            self.group_name,
            self.channel_name
        )

        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(
                self.group_name,
                self.channel_name
            )

    async def order_status_update(self, event):
        await self.send(text_data=json.dumps({
            "order_id": event["order_id"],
            "status": event["status"],
            "status_display": event["status_display"],
            "payment_status": event["payment_status"],
            "payment_status_display": event["payment_status_display"],
            "remarks": event["remarks"],
        }))