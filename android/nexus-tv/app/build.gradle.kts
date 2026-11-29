plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "com.nexus.tvyama"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.nexus.tvyama"
        minSdk = 28
        targetSdk = 35
        versionCode = 1
        versionName = "0.1.0"
    }

    signingConfigs {
        create("release") {
            // packaging/build.ps1 ortam değişkenleriyle verir; yoksa debug imzası kullanılır
            val ks = System.getenv("NEXUS_TV_KEYSTORE")
            if (ks != null && file(ks).exists()) {
                storeFile = file(ks)
                storePassword = System.getenv("NEXUS_TV_KEYSTORE_PASS")
                keyAlias = System.getenv("NEXUS_TV_KEY_ALIAS") ?: "nexus-tv"
                keyPassword = System.getenv("NEXUS_TV_KEY_PASS") ?: System.getenv("NEXUS_TV_KEYSTORE_PASS")
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            signingConfig = if (System.getenv("NEXUS_TV_KEYSTORE") != null)
                signingConfigs.getByName("release") else signingConfigs.getByName("debug")
        }
    }
    buildFeatures {
        buildConfig = true
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
}

dependencies {
    implementation(project(":core"))
}
