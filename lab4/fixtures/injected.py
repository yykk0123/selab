"""Intentionally defective examples. Never imported by the application."""
import hashlib
import subprocess


def weak_digest(data):
    return hashlib.md5(data).hexdigest()


def shell_command(user_input):
    return subprocess.run(user_input, shell=True)


def missing_name():
    return unknown_payment


def duplicate_key():
    return {'paid': 100, 'paid': 0}


def identity_compare(amount):
    return amount is 100
