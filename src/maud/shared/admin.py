from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from maud.shared.models import User

# Usuários do admin: cadastro como o do Django (criar staff, trocar senha).
admin.site.register(User, UserAdmin)
