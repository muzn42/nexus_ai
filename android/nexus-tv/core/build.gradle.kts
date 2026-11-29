// NEXUS TV — Android'den bağımsız saf mantık (protokol, metin sığdırma, bağlantı durumu).
plugins {
    id("org.jetbrains.kotlin.jvm")
}

java {
    sourceCompatibility = JavaVersion.VERSION_17
    targetCompatibility = JavaVersion.VERSION_17
}
kotlin {
    jvmToolchain(17)
}

dependencies {
    // org.json Android'de platformun parçası; burada yalnızca derleme/test için
    compileOnly("org.json:json:20240303")
    testImplementation("org.json:json:20240303")
    testImplementation("junit:junit:4.13.2")
}
