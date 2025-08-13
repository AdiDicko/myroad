from django.db import models
from django.contrib.auth.models import BaseUserManager, AbstractBaseUser, PermissionsMixin
from django.db.models import Q
from django.core.validators import MaxLengthValidator
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from geopy.distance import geodesic
import os 
from django.db.models.signals import pre_delete
from django.dispatch import receiver

# Create your models here.
class UserManager(BaseUserManager):
    def create_user(self, email, nom, prenom, password=None, **extra_fields):
        if not email:
            raise ValueError('L\'email doit être fourni')
        email = self.normalize_email(email)
        user = self.model(
            email=email,
            nom=nom,
            prenom=prenom,
            **extra_fields
        )
        user.set_password(password)
        user.save(using=self._db)
        return user
    
    def create_superuser(self, email, nom, prenom, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_active', True)
        
        return self.create_user(email, nom, prenom, password, **extra_fields)
       
class Utilisateur(AbstractBaseUser, PermissionsMixin) :
    nom = models.CharField(max_length=150)
    prenom = models.CharField(max_length=150)
    email = models.EmailField(unique=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    photo_profil = models.ImageField(upload_to='profil/%Y/%m/%d/', blank=True, null=True, default='profil/default.jpeg')
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['nom', 'prenom']
    
    objects = UserManager()
    
    def __str__(self):
        return f"{self.nom} {self.prenom}"
       
    def has_perm(self, perm, obj=None):
        return self.is_superuser
    
    def has_module_perms(self, app_label):
        return self.is_superuser
    
    def save(self, *args, **kwargs):
        if self.pk:
            try:
                old = Utilisateur.objects.get(pk=self.pk)
                if old.photo_profil and old.photo_profil != self.photo_profil and old.photo_profil.name != 'profil/default.jpeg':
                    if os.path.isfile(old.photo_profil.path):
                        os.remove(old.photo_profil.path)
            except Utilisateur.DoesNotExist:
                pass
        super().save(*args, **kwargs)

class Profil(models.Model) :
    utilisateur = models.OneToOneField(
        Utilisateur,
        on_delete= models.CASCADE,
        related_name='profil',
        verbose_name='Utilisateur')
    photo_profil = models.ImageField(upload_to="pdp_user/", blank=True, null=True, default='pdp_user/default.jpeg')
    
    @receiver(pre_delete, sender=Utilisateur)
    def delete_user_profile(sender, instance, **kwargs):
        if hasattr(instance, 'profil') and instance.profil.photo_profil:
            if instance.profil.photo_profil.name != 'pdp_user/default.jpeg':
                instance.profil.photo_profil.delete(save=False)
        instance.profil.delete()
    
@receiver(pre_delete, sender=Utilisateur)
def delete_profile_photo(sender, instance, **kwargs):
    if instance.photo_profil and instance.photo_profil.name != 'profil/default.jpeg':
        instance.photo_profil.delete(save=False)
    
    
class ModeleVehicule(models.Model):
    MARQUES = [
        ("TOYOTA", "toyota"),
        ("MERCEDES", "mercedes"),
        ("APACHE", "apache"),
        ("HONDA", "honda")
        ]
    
    nom = models.CharField(max_length=100)
    marque = models.CharField(max_length=180, choices=MARQUES)
    consommation_usuelle = models.FloatField(help_text="Litres de carburant consommés pour 100 km")
    
    def __str__(self):
        return f"{self.nom} {self.marque}"

class Vehicule(models.Model) : 
    id_proprietaire = models.ForeignKey(Utilisateur, on_delete=models.CASCADE)
    modele_vehicule = models.ForeignKey(ModeleVehicule, on_delete=models.PROTECT)
    plaque_immatriculation = models.CharField(max_length=20)

    def __str__(self):
        return f"{self.modele_vehicule} ({self.plaque_immatriculation})"



class Voyage(models.Model):
    TRANSPORT_CHOICES = [
        ('VEHICULES', 'Mes véhicules'),
        ('A_PIED', 'A pied'),
        ('TRANSPORT_PUBLIC', 'Transport public'),
    ]
    nom = models.CharField(max_length=100, default="Voyage")
    point_depart = models.CharField(max_length=255) #coordonées
    destination = models.CharField(max_length=255) #coordonnées
    point_depart_text = models.CharField(max_length=255, blank=True)  # adresse textuelle
    destination_text = models.CharField(max_length=255, blank=True)  # adresse textuelle
    id_voyageur = models.ForeignKey(Utilisateur, on_delete=models.CASCADE, related_name="organisateur")
    mode_transport = models.CharField(max_length=60, choices=TRANSPORT_CHOICES, default="A pied")
    vehicule_utilise = models.ManyToManyField(Vehicule, blank=True, related_name="voyages")
    distance_km = models.FloatField(help_text="Distance en kilomètre")
    date_depart = models.DateTimeField()
    note = models.TextField(blank=True, null=True)
    compagnons = models.ManyToManyField(Utilisateur,  blank=True, related_name='voyage_compagnon')
    participant = models.ManyToManyField(Utilisateur, through="VoyageCollaboratif",  related_name='voyages_participes')
    date_creation = models.DateTimeField(auto_now_add=True)
    class Meta:
        verbose_name = "Voyage"
        verbose_name_plural = "Voyages"
        ordering = ['-date_depart']
    
    def __str__(self):
        return f"{self.point_depart} -> {self.destination}"
    
    def calculer_distance(self):
        if self.point_depart and self.destination:
            try: 
                lat1, lon1 = map(float, self.point_depart.split(','))
                lat2, lon2 = map(float, self.destination.split(','))
                return round(geodesic((lat1, lon1), (lat2, lon2)).km, 2)
            except Exception as e:
                print(f"Erreur calcul distance: {e}")
                return None
        return None
    
    def save(self, *args, **kwargs) :
        if not self.distance_km :
            self.distance_km = self.calculer_distance() or 0
        super().save(*args, **kwargs)
    
    def consommation_estimee(self):
        if self.vehicule_utilise and self.vehicule_utilise.modele_vehicule:
            consommation = (self.distance_km * self.vehicule_utilise.modele_vehicule.consommation_usuelle)/100
            return round(consommation, 2)
        return None
    
    def clean(self):
    # Ne pas faire ces vérifications si l'instance n'a pas encore d'ID
        if not self.pk:
            return

        if self.mode_transport == 'VEHICULES' and not self.vehicule_utilise.exists():
            raise ValidationError("Vous devez choisir un de vos véhicules")
        if self.mode_transport != 'VEHICULES' and self.vehicule_utilise.exists():
            raise ValidationError("Vous ne pouvez pas choisir un véhicule si vous ne voyagez pas avec vos moyens de transport")

    # Changez 'compagnon' en 'compagnons' pour correspondre au champ du modèle
        for compagnon in self.compagnons.all():
            if not MesAmis.sont_amis(self.id_voyageur, compagnon):
                raise ValidationError("Vous ne pouvez pas ajouter un compagnon qui n'est pas votre ami")    

    @classmethod
    def get_compagnon(cls, user1, user2):
        if not MesAmis.sont_amis(user1, user2) :
            return cls.objects.none()
        
        return cls.objects.filter(
            models.Q(id_voyageur=user1, compagnon=user2) | models.Q(id_voyageur=user2, compagnon=user1)
        ).order_by('date_depart')
    
    def get_vehicule_disponible(self):
        participant_ids = self.participant.values_list('id', flat=True)
        return Vehicule.objects.filter(id_proprietaire__in=participant_ids).distinct()
   
    def ajouter_participant(self, utilisateur, est_organisateur=False):
        if utilisateur != self.id_voyageur and not MesAmis.sont_amis(utilisateur, self.id_voyageur):
            raise ValidationError("Vous ne pouvez voyagez qu'avec vos amis")

        VoyageCollaboratif.objects.create(
            utilisateur=utilisateur,
            voyage=self,
            est_organisateur=est_organisateur,
            peut_modifier=est_organisateur
        )
        participation = self.voyagecollaboratif_set.get(utilisateur=utilisateur)
        participation.vehicule_possible.set(utilisateur.vehicule_set.all())

    
    def retirer_participant(self, utilisateur, demandeur) :
        if not self.voyagecollaboratif_set.filter(utilisateur=demandeur, est_organisateur=True):
            raise ValidationError("Vous ne pouvez pas retirez un autre participant si vous n'etes pas l'organisateur")
        
        self.voyagecollaboratif_set.filter(utilisateur=utilisateur).delete()
        self.vehicule_utilise.remove(*utilisateur.vehicule_set.all())
        
    def modifier_voyage(self, utilisateur) :
        participation = self.voyagecollaboratif_set.filter(utilisateur=utilisateur).first()
        return participation and (participation.peut_modifier or  participation.est_organisateur)
    
    def ajouter_vehicule(self, vehicule, utilisateur):
        if not self.peut_modifier_voyage(utilisateur):
            raise ValidationError("Vous n'avez pas la permission d'ajouter un véhicule")
        
        if vehicule not in self.get_vehicules_disponibles():
            raise ValidationError("Ce véhicule n'appartient à aucun participant")
        
        self.vehicules_utilises.add(vehicule)
    
    def retirer_vehicule(self, vehicule, utilisateur):
        if not self.peut_modifier_voyage(utilisateur):
            raise ValidationError("Vous n'avez pas la permission de retirer un véhicule")
        
        self.vehicules_utilises.remove(vehicule)
    
        
class VoyageCollaboratif(models.Model) :
    utilisateur = models.ForeignKey(Utilisateur, on_delete=models.CASCADE)
    voyage = models.ForeignKey(Voyage, on_delete=models.CASCADE)
    vehicule_possible = models.ManyToManyField(Vehicule)
    est_organisateur = models.BooleanField(default=False)
    peut_modifier = models.BooleanField(default=False)
    
    class Meta:
        verbose_name = _("Participation au voyage")
        verbose_name_plural = _("Participations aux voyages")
    
    def __str__(self):
        role = "Organisateur" if self.est_organisateur else "Participant"
        return f"{self.utilisateur} ({role}) - {self.voyage}"
    
    def save(self, *args, **kwargs):
        if self.est_organisateur :
            self.peut_modifier = True 
            self.peut_inviter = True
            self.peut_retirer = True 
        super().save(*args, **kwargs)
        
        if not self.vehicule_possible.exists() :
            self.vehicule_possible.set(self.utilisateur.vehicule_set.all())
    

class MesAmis(models.Model) :
    STATUS = [
        ('EN_ATTENTE', 'en attente'),
        ('ACCEPTE', 'accepte'),
        ('REJETE', 'rejete')
    ]
    expediteur = models.ForeignKey(Utilisateur, on_delete=models.CASCADE, related_name="envoi_demande")
    destinataire = models.ForeignKey(Utilisateur, on_delete=models.CASCADE, related_name="receptionne_demande")
    status_demande = models.CharField(max_length=20, choices=STATUS, default='en attente')
    date_demande = models.DateTimeField(auto_now_add=True)
    
    class Meta :
        unique_together = ('expediteur', 'destinataire')
        verbose_name = "Relation utilisateur"
        verbose_name_plural = "Relations utilisateur"
    
    def __str__(self):
        return f"{self.expediteur} -> {self.destinataire} ({self.get_status_demande_display()})"
    
    @classmethod
    def sont_amis(cls, user1, user2):
        return MesAmis.objects.filter((Q(expediteur=user1, destinataire=user2) | Q(expediteur=user2, destinataire=user1)), status_demande="ACCEPTE").exists()
    
    @classmethod
    def get_amis(cls, user):
        sent = cls.objects.filter(expediteur=user, status_demande="ACCEPTE").values_list('destinataire', flat=True)
        received = cls.objects.filter(destinataire=user, status_demande="ACCEPTE").values_list('expediteur', flat=True)
        
        amis_ids = list(sent) + list(received)
        return Utilisateur.objects.filter(id__in=amis_ids)
    
    @classmethod
    def get_demandes_envoyes(cls, user) :
        return cls.objects.filter(expediteur=user, status_demande="en attente")
    
    @classmethod
    def get_demandes_recues(cls, user):
        return cls.objects.filter(destinataire=user, status_demande="en attente")
    
class Message(models.Model) :
    expediteur = models.ForeignKey(Utilisateur, on_delete=models.CASCADE, related_name="messages_envoyes")
    destinataire = models.ForeignKey(Utilisateur, on_delete=models.CASCADE, related_name="messages_recus")
    
    contenu = models.CharField(max_length=1000, validators=[MaxLengthValidator(1000)], verbose_name="Contenu du message")
    images = models.ImageField(upload_to='messages/photos/%Y/%m/%d/', blank=True, null=True)
    date_envoi = models.DateTimeField(auto_now_add=True)
    repondre = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name="reponses")
    lu = models.BooleanField(
        default=False,
        verbose_name="Message lu"
    )
    class Meta :
        ordering = ('date_envoi',)
        verbose_name = "Message"
        verbose_name_plural = "Messages"
        indexes = [
            models.Index(fields=['expediteur', 'destinataire']),
            models.Index(fields=['date_envoi']),
            models.Index(fields=['lu']),
        ]
        
    def __str__(self):
        return f"{self.expediteur} → {self.destinataire}: {self.contenu[:30]}"
    
    @classmethod
    def get_messages(cls, user1, user2):
        return Message.objects.filter(Q(expediteur=user1, destinataire=user2) | Q(expediteur=user2, destinataire=user1)).all()
    
    @classmethod
    def marquer_comme_lu(cls, user, expediteur=None):
        queryset = cls.objects.filter(destinataire=user, lu=False)
        if expediteur:
            queryset = queryset.filter(expediteur=expediteur)
        return queryset.update(lu=True)
    
    def repondre_message(self) :
        if self.repondre :
            self.repond_a = True
            return f"@{self.repondre.expediteur.prenom} : {self.repondre.contenu}"
        return self.contenu
        