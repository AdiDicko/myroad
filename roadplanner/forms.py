from .models import Utilisateur, Message, Voyage, Vehicule, MesAmis, Profil
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django import forms
from django.contrib.auth import login, authenticate, logout

class CustomUserCreationForm(UserCreationForm):
    email = forms.EmailField(
        label="Email",
        widget=forms.EmailInput(attrs={'class': 'form-control'})
    )
    nom = forms.CharField(
        label="Nom", 
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    prenom = forms.CharField(
        label="Prénom",
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    
    class Meta:
        model = Utilisateur
        fields = ('email', 'nom', 'prenom', 'password1', 'password2')
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Personnalisation des champs hérités
        self.fields['password1'].widget.attrs.update({'class': 'form-control'})
        self.fields['password2'].widget.attrs.update({'class': 'form-control'})
        self.fields['password1'].label = "Mot de passe"
        self.fields['password2'].label = "Confirmation du mot de passe"

class CustomAuthenticationForm(AuthenticationForm):
    username = forms.EmailField(
        label="Email",
        widget=forms.EmailInput(attrs={'class': 'form-control'})
    )
    password = forms.CharField(
        label="Mot de Passe",
        widget=forms.PasswordInput(attrs={'class': 'form-control'})
    )
    
    def clean(self):
        email = self.cleaned_data.get('username')
        password = self.cleaned_data.get('password')

        if email is not None and password:
            self.user_cache = authenticate(
                self.request,
                username=email,
                password=password
            )
            if self.user_cache is None:
                raise forms.ValidationError(
                    "Email ou mot de passe incorrect."
                )
            else:
                self.confirm_login_allowed(self.user_cache)

        return self.cleaned_data

class ChercherUser(forms.Form) :
    query = forms.CharField(
        label="Trouver mes amis",
        max_length=150,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Rechercher des amis de voyages'})
    )
    
class PhotoProfilForm(forms.ModelForm):
    class Meta :
        model = Profil
        fields = ['photo_profil']
        widgets = {
            'photo_profil': forms.FileInput(attrs={'class':'form-control', 'accept':'image/*'})
        }
        
class MessageForm(forms.ModelForm):
    reponse_id = forms.IntegerField(required=False, widget=forms.HiddenInput())
    class Meta:
        model = Message
        fields = ['contenu', 'images', 'reponse_id']
        widgets = {
            'contenu': forms.Textarea(attrs={
                'class': 'form-control',
                'placeholder': 'Écrivez votre message...',
                'rows': 3,
                'id': 'id_contenu',
                'maxlength': '1000'
            }),
            'images': forms.ClearableFileInput(attrs={  # Modification ici
                'class': 'form-control',
                'accept': 'image/*'
            })
        }
        labels = {
            'contenu': '',
            'images': 'Joindre une image'
        }
        
class VoyageForm(forms.ModelForm):
    point_depart_cord = forms.CharField(
        widget=forms.HiddenInput(),
        required=True,
        label="Coordonne de depart"
    )
    destination_cord = forms.CharField(
        widget=forms.HiddenInput(),
        required=True,
        label="Coordonnée d'arrivée"
    )

    compagnons = forms.ModelMultipleChoiceField(
        queryset=Utilisateur.objects.none(),
        required=False,
        widget=forms.SelectMultiple(attrs={'class': 'form-control'})
    )
    vehicule_utilise = forms.ModelMultipleChoiceField(
        queryset=Vehicule.objects.none(),
        required=False,
        widget=forms.SelectMultiple(attrs={'class': 'form-control'})
    )

    class Meta:
        model = Voyage
        fields = ['nom', 'mode_transport', 'date_depart', 'note', 'point_depart', 'destination', 
              'point_depart_text', 'destination_text', 'compagnons', 'vehicule_utilise']
        widgets = {
            'nom': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Donnez un petit nom fun à votre projet',
            }),
            'mode_transport': forms.Select(attrs={
                'class': 'form-control',
            }),
            'date_depart': forms.DateTimeInput(attrs={
                'class': 'form-control',
                'type': 'datetime-local',
            }),
            'note': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3
            }),
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)

        if user:
            self.fields['compagnons'].queryset = MesAmis.get_amis(user)
            
            if self.instance.pk:
                self.fields['vehicule_utilise'].queryset = self.instance.get_vehicule_disponible()
            else:
                self.fields['vehicule_utilise'].queryset = Vehicule.objects.filter(id_proprietaire=user)

    def clean(self):
        cleaned_data = super().clean()
        point_depart = cleaned_data.get('point_depart_cord')
        destination = cleaned_data.get('destination_cord')

        if point_depart:
            cleaned_data['point_depart'] = point_depart
        if destination:
            cleaned_data['destination'] = destination

        return cleaned_data