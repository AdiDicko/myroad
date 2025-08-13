import json
from channels.generic.websocket import AsyncWebsocketConsumer
from .models import Message, Utilisateur
from django.shortcuts import get_object_or_404

class ChatConsumer(AsyncWebsocketConsumer) :
    async def connect(self):
        self.room_name = self.scope['url_route']['kwargs']['room_name']
        self.room_group_name = f"chat_{self.room_name}"
        
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )
        await self.accept()
        
    async def disconnect(self, close_code):
       await self.channel_layer.group_discard(
           self.room_group_name,
           self.channel_name
       )
    
    async def receive(self, text_data):
        text_data_json = json.loads(text_data)
        message = text_data_json['message']
        sender_id = text_data_json['sender_id']
        receiver_id = text_data_json['receiver_id']
        
        sender = get_object_or_404(Utilisateur, id=sender_id)
        receiver = get_object_or_404(Utilisateur, id=receiver_id)
        
        Message.objects.create(
            expediteur = sender,
            destinataire = receiver,
            contenu = message
        )
        
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                'type': 'chat_message',
                'message': message,
                'sender_id': sender_id,
                'receiver_id': receiver_id
            }
        )
        
    async def chat_message(self, event):
        message = event['message']
        sender_id = event['sender_id']
        receiver_id = event['receiver_id']
        
        await self.send(text_data=json.dumps({
            'message': message,
            'receiver_id': receiver_id,
            'sender_id': sender_id
        }))