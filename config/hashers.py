"""Parol hash: PBKDF2-SHA256, 600 000 iteratsiya (OWASP tavsiyasi).

Django 6 standarti 1 500 000 — 2 yadroli serverda bitta login ~1.4 s protsessorni band qiladi, ertalab ko'p ota-ona/ustoz
bir vaqtda kirganda navbat o'nlab soniyaga cho'zilardi. Algoritm nomi o'sha (`pbkdf2_sha256`), shuning uchun eski parollar
tekshiriladi va egasi keyingi kirganda avtomatik shu iteratsiyaga qayta hashlanadi.
"""
from django.contrib.auth.hashers import PBKDF2PasswordHasher


class PBKDF2Hasher(PBKDF2PasswordHasher):
    iterations = 600_000
