[app]
title = Monitor Patio
package.name = monitorpatio
package.domain = org.empireintence
source.dir = .
source.include_exts = py,png,jpg,kv,atlas
version = 1.3w
requirements = python3,kivy,pyjnius
orientation = portrait
android.permissions = INTERNET,FOREGROUND_SERVICE,WAKE_LOCK,POST_NOTIFICATIONS
android.api = 33
android.minapi = 24
android.ndk = 28c
android.androidx = True
android.accept_sdk_license = True
android.archs = arm64-v8a, armeabi-v7a
services = painel:painel.py:foreground:foregroundServiceType=dataSync
