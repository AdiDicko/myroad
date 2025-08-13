from django.shortcuts import render, redirect
from django.http import HttpResponse, JsonResponse
from .forms import CustomUserCreationForm, CustomAuthenticationForm, PhotoProfilForm, MessageForm, VoyageForm
from .models import Utilisateur, MesAmis, Message, Voyage, Profil
from django.contrib import messages
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.decorators import login_required
from .backends import EmailBackend
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.urls import reverse
import os
import logging
from django.conf import settings

logger = logging.getLogger(__name__)


# Create your views here.

def index(request) :
    if request.user.is_authenticated :
        return render(request, 'ma_page.html')
    return redirect("connection")
   
def inscription(request) : 
    if request.method == "POST" :
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            user.backend = 'roadplanner.backends.EmailBackend'
            login(request, user)
            messages.success(request, "Félicitation votre compte a été créer")
            return redirect('ma_page')
    else : 
        form = CustomUserCreationForm()
    return render(request, 'inscription.html', {
        'form': form
    })

def connection(request):
    if request.user.is_authenticated:
        return redirect('ma_page')
        
    if request.method == "POST":
        form = CustomAuthenticationForm(request, data=request.POST)
        if form.is_valid():
            email = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(request, username=email, password=password)
            
            if user is not None:
                login(request, user)
                messages.success(request, f"Bienvenue {user.prenom} {user.nom} !")
                return redirect('ma_page')
        
        messages.error(request, "Email ou mot de passe incorrect")
    else:
        form = CustomAuthenticationForm()
    
    return render(request, 'connection.html', {'form': form})

@login_required
def deconnection(request) :
    logout(request)
    return redirect("connection")

@login_required
def ma_page(request):
    user = request.user
    profil, created = Profil.objects.get_or_create(utilisateur=user)

    if request.method == "POST" and 'photo_profil' in request.FILES:
        form = PhotoProfilForm(request.POST, request.FILES, instance=profil)
        if form.is_valid():
            new_photo = request.FILES['photo_profil']
            if profil.photo_profil:  # Si une photo existe déjà
                # Supprimer l'ancienne photo si ce n'est pas la photo par défaut
                if profil.photo_profil.name != 'pdp_user/default.jpeg':
                    try:
                        os.remove(profil.photo_profil.path)
                    except Exception as e:
                        logger.error(f"Erreur suppression ancienne photo: {e}")

            form.save()
            messages.success(request, 'Photo mise à jour avec succès!')
            return redirect('ma_page')
    else:
        form = PhotoProfilForm(instance=profil)

    return render(request, 'ma_page.html', {'form': form})

def changer_profil(request) :
    profil, created = Profil.objects.get_or_create(utilisateur=request.user)
    if request.method == "POST" :
        form = PhotoProfilForm(request.POST, request.FILES, instance=profil)
        if form.is_valid():
            form.save()
            messages.success(request, 'Profil mis à jour avec succès!')
            return redirect('ma_page')
    else : 
        form = PhotoProfilForm(instance=profil)
    return render(request, "changer_profil.html", {"form": form})

def chercherami(request):
    query = request.GET.get('query', '')
    resultat = Utilisateur.objects.none()
    if query :
        resultat = Utilisateur.objects.filter(Q(nom__icontains=query)| Q(prenom__icontains=query) | Q(email__icontains=query)).exclude(id=request.user.id).select_related('profil')
   
    return render(request, 'chercherami.html', {'resultat': resultat, 'query':query})

@login_required
def ajouter_ami(request, user_id):
    destinataire = get_object_or_404(Utilisateur, id=user_id)

    if destinataire == request.user:
        messages.error(request, "Vous ne pouvez pas être votre propre ami.")
        return redirect('chercherami')

    if MesAmis.sont_amis(request.user, destinataire):
        messages.error(request, "Vous êtes déjà amis.")
        return redirect("chercherami")

    if MesAmis.objects.filter(expediteur=request.user, destinataire=destinataire, status_demande="EN_ATTENTE").exists():
        messages.error(request, "Vous avez déjà envoyé une demande d'ami à cet utilisateur.")
        return redirect("chercherami")

    MesAmis.objects.create(
        expediteur=request.user,
        destinataire=destinataire,
    )
    messages.success(request, f"Vous avez envoyé une invitation à {destinataire.prenom}.")
    return redirect('chercherami')

@login_required
def mes_demandes(request) :
    demandes = MesAmis.get_demandes_envoyes(request.user)
    return render(request, 'mes_demandes.html', {'demandes': demandes})

@login_required
def mes_demandes_attentes(request) :
    demandes = MesAmis.get_demandes_recues(request.user)
    return render(request, 'mes_demandes_attentes.html', {'demandes': demandes})

@login_required
def gerer_demande(request, demande_id, action):
    demande = get_object_or_404(MesAmis, id=demande_id, destinataire=request.user)
    if action == 'accepte' :
        demande.status_demande= "ACCEPTE"
        demande.save()
        messages.success(request, f"Vous etes desormais amis avec {demande.expediteur}")
    elif action == 'rejete' :
        demande.status_demande = "REJETE"
        demande.save()
        messages.info(request, f"Vous avez rejeter la demande de {demande.expediteur}")
    else :
        messages.error(request, "Action invalides")
    
    return redirect('mes_demandes_attentes')
    
@login_required
def mes_amis(request) :
    amis = MesAmis.get_amis(request.user)
    messages_non_lus = Message.objects.filter(destinataire=request.user, lu=False).select_related('expediteur')
    return render(request, "mes_amis.html", {"amis": amis, "messages_non_lus": messages_non_lus})

@login_required
def supprimer_ami(request, user_id):
    ami = get_object_or_404(MesAmis, id=user_id)
    
    MesAmis.objects.filter(
        (Q(expediteur=request.user, destinataire=ami) | 
         Q(expediteur=ami, destinataire=request.user)),
        status_demande='ACCEPTE'
    ).delete()
    
    messages.success(request, f"Vous n'etes plus amies avec {ami.prenom}")
    return redirect("mes_amis")

@login_required
def chatPage(request, user_id):
    destinataire = get_object_or_404(Utilisateur, id=user_id)
    
    if not MesAmis.sont_amis(request.user, destinataire):
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return JsonResponse({'status': 'error', 'message': 'Vous devez être ami pour échanger des messages'}, status=403)
        messages.error(request, "Vous devez être ami pour échanger des messages")
        return redirect("mes_amis")
    
    if request.method == "POST":
        form = MessageForm(request.POST, request.FILES)
        if form.is_valid():
            try:
                message = form.save(commit=False)
                message.expediteur = request.user
                message.destinataire = destinataire
                
                if 'reponse_id' in request.POST and request.POST['reponse_id']:
                    try:
                        message.repondre = Message.objects.get(id=request.POST['reponse_id'])
                    except Message.DoesNotExist:
                        pass
                
                message.save()
                
                # Marquer comme lu pour l'expéditeur
                Message.marquer_comme_lu(request.user, destinataire)
                
                if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                    return JsonResponse({
                        'status': 'success',
                        'message_id': message.id,
                        'content': message.contenu,
                        'image_url': message.images.url if message.images else None,
                        'date': message.date_envoi.strftime("%d/%m/%Y %H:%M"),
                        'sender_id': message.expediteur.id,
                        'sender_name': f"{message.expediteur.prenom} {message.expediteur.nom}",
                        'is_read': True,
                        'reply_to': message.repondre.id if message.repondre else None,
                        'reply_to_content': message.repondre.contenu if message.repondre else None,
                        'reply_to_sender': message.repondre.expediteur.prenom if message.repondre else None
                    })
                return redirect('chat_page', user_id=user_id)
            except Exception as e:
                if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                    return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
                messages.error(request, f"Erreur lors de l'envoi: {str(e)}")
                return redirect('chat_page', user_id=user_id)
        else:
            errors = {f: [str(e) for e in error_list] for f, error_list in form.errors.items()}
            if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                return JsonResponse({'status': 'error', 'errors': errors}, status=400)
            for field, error_list in form.errors.items():
                for error in error_list:
                    messages.error(request, f"{field}: {error}")
    
    # Récupération des messages
    messages_envoyees = Message.get_messages(request.user, destinataire).order_by('date_envoi')
    
    # Marquer les messages comme lus
    Message.objects.filter(
        destinataire=request.user,
        expediteur=destinataire,
        lu=False
    ).update(lu=True)
    
    # Réponse AJAX pour GET
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        messages_data = [{
            'id': m.id,
            'content': m.contenu,
            'image_url': m.images.url if m.images else None,
            'date': m.date_envoi.strftime("%d/%m/%Y %H:%M"),
            'sender_id': m.expediteur.id,
            'sender_name': f"{m.expediteur.prenom} {m.expediteur.nom}",
            'is_read': m.lu,
            'reply_to': m.repondre.id if m.repondre else None,
            'reply_to_content': m.repondre.contenu if m.repondre else None,
            'reply_to_sender': m.repondre.expediteur.prenom if m.repondre else None
        } for m in messages_envoyees]
        return JsonResponse({'messages': messages_data})
    
    # Rendu normal
    form = MessageForm()
    return render(request, "chat_page.html", {
        "messages_envoyees": messages_envoyees,
        "form": form,
        "destinataire": destinataire
    })

@login_required 
def delete_message(request, message_id):
    message = get_object_or_404(Message, id=message_id)
    if message.expediteur != request.user : 
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'status': 'error', 'message': 'Vous n\'avez pas le droit de supprimer ce message'}, status=403)
        messages.error(request, "Vous n'êtes pas autorisé à supprimer ce message")
        return redirect('chat_page', user_id=message.destinataire.id)
    destinataire_id = message.destinataire.id
    message.delete()
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest' :
        return JsonResponse({'status': 'success',
                              'redirect_url': reverse('chat_page', kwargs={'user_id': destinataire_id})})
    
    message.success(request, "Message supprimé")
    return redirect('chat_page', user_id=destinataire_id)

@login_required
def mes_voyages(request):
    try:
        # Récupère tous les voyages où l'utilisateur est impliqué (organisateur, participant ou compagnon)
        voyages = Voyage.objects.filter(
            Q(id_voyageur=request.user) | 
            Q(participant=request.user) |
            Q(compagnons=request.user)
        ).distinct().order_by('-date_depart')
        
        return render(request, "mes_voyages.html", {
            "voyages": voyages,  # Notez que le nom de variable doit correspondre au template
            "show_maps": False
        })
    except Exception as e:
        print(f"Erreur: {str(e)}")
        return render(request, "mes_voyages.html", {"voyages": voyages})
    
@login_required
def creer_voyage(request):
    if request.method == "POST":
        form = VoyageForm(request.POST, user=request.user)
        if form.is_valid():
            voyage = form.save(commit=False)
            voyage.id_voyageur = request.user

            # Récupération et assignation des coordonnées
            voyage.point_depart = form.cleaned_data.get('point_depart_cord')
            voyage.destination = form.cleaned_data.get('destination_cord')

            if not voyage.point_depart or not voyage.destination:
                messages.error(request, "Veuillez sélectionner un point de départ et une destination valides")
                return render(request, "creer_voyage.html", {"form": form})

            voyage.save()
            form.save_m2m()
            voyage.ajouter_participant(request.user, est_organisateur=True)

            messages.success(request, "Voyage créé avec succès!")
            return redirect('mes_voyages')
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f"{field}: {error}")
    else:
        form = VoyageForm(user=request.user)

    return render(request, "creer_voyage.html", {"form": form})


@login_required
def modifier_voyage(request, voyage_id) :
    voyage = get_object_or_404(Voyage, id=voyage_id)
    if request.method == "POST" :
        form = VoyageForm(request.POST, user=request.user, instance=voyage)
        if form.is_valid() :
            voyage_edit = form.save(commit=False)
            voyage_edit.save()
            form.save_m2m()
            return redirect('mes_voyages')
    else :
        form = VoyageForm(user=request.user, instance=voyage)
    return render(request, "creer_voyage.html", {"form":form, "voyage":voyage})