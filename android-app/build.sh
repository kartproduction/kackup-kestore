#!/bin/sh
# Ubuntu: apt-get install aapt apksigner zipalign dalvik-exchange libandroid-23-java default-jdk-headless
# Usage: KEYSTORE=my.keystore STOREPASS=secret sh build.sh   (keep your keystore private)
set -e
cd "$(dirname "$0")"
JAR=/usr/lib/android-sdk/platforms/android-23/android.jar
T=$(mktemp -d)
mkdir "$T/classes"
javac -nowarn -encoding UTF-8 -source 8 -target 8 -bootclasspath $JAR -d "$T/classes" src/*.java
dalvik-exchange --dex --min-sdk-version=26 --output="$T/classes.dex" "$T/classes"
aapt package -f -M AndroidManifest.xml -S res -I $JAR -F "$T/raw.apk"
(cd "$T" && aapt add raw.apk classes.dex >/dev/null)
zipalign -f 4 "$T/raw.apk" "$T/aligned.apk"
apksigner sign --ks "$KEYSTORE" --ks-pass "pass:$STOREPASS" --out ../release/kackup-kestore.apk "$T/aligned.apk"
rm -rf "$T"
