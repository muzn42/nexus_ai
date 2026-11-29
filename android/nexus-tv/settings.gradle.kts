pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositories {
        google()
        mavenCentral()
    }
}
rootProject.name = "nexus-tv"
include(":core")
// Android modülü yalnızca SDK yolu biliniyorsa (local.properties / ANDROID_HOME) dahil edilir;
// böylece saf mantık testleri (:core:test) SDK olmadan da çalışır.
if (file("local.properties").exists() || System.getenv("ANDROID_HOME") != null) {
    include(":app")
}
