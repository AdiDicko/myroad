from .models import Message

def message_context(request):
    context = {
        'messages_non_vus': 0
    }
    if request.user.is_authenticated : 
      context['messages_non_vus'] = Message.objects.filter(
                lu = False,
                destinataire = request.user
            ).count()
    
    return context