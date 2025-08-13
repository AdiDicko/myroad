"""
URL configuration for mysite project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from roadplanner import views 
from django.conf.urls.static import static
from django.conf import settings

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.index, name="index"),
    path('inscription/', views.inscription, name="inscription"),
    path('connection/', views.connection, name="connection"),
    path('logout/', views.deconnection, name="deconnection"),
    path('ma_page/', views.ma_page, name="ma_page"),
    path('changer_profil/', views.changer_profil, name="changer_profil"),
    path('search/', views.chercherami, name="chercherami"),
    path("amis/", views.mes_amis, name="mes_amis"),
    path("ajouter_ami/<int:user_id>/", views.ajouter_ami, name="ajouter_ami"),
    path("amis/mes_demandes", views.mes_demandes, name="mes_demandes"),
    path("amis/mes_demandes_attentes", views.mes_demandes_attentes, name="mes_demandes_attentes"),
    path("amis/gerer_demande/<int:demande_id>/<str:action>/", views.gerer_demande, name="gerer_demande"),
    path("amis/supprimer_ami/<int:user_id>/", views.supprimer_ami, name="supprimer_ami"),
    path("chatpage/<int:user_id>/", views.chatPage, name="chat_page"),
    path("delete-message/<int:message_id>/", views.delete_message, name="delete_message"),
    path("mes_voyages/", views.mes_voyages, name="mes_voyages"),
    path("creer_voyage/", views.creer_voyage, name="creer_voyage"),
    path("modifier_voyage/<int:voyage_id>", views.modifier_voyage, name="modifier_voyage")
]+ static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)


if settings.DEBUG:
     urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
     urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
     from roadplanner.routing import websocket_urlpatterns
     urlpatterns += [
        path('ws/', include(websocket_urlpatterns)),
    ]