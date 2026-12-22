plugins { id("com.android.application") }

// One version number for every platform: VERSION in engine.py
val noorVersion = Regex("^VERSION = \"(.+?)\"", RegexOption.MULTILINE)
    .find(rootDir.resolve("../engine.py").readText())!!.groupValues[1]
val key: String? = System.getenv("NOOR_KEYSTORE")

android {
    namespace = "io.github.sadmansaq1b.noorwallpaper"
    compileSdk = 36

    defaultConfig {
        applicationId = "io.github.sadmansaq1b.noorwallpaper"
        minSdk = 26
        targetSdk = 36
        versionName = noorVersion
        versionCode = noorVersion.split(".").fold(0) { n, part -> n * 100 + part.toInt() }
        testInstrumentationRunner = "io.github.sadmansaq1b.noorwallpaper.SelfTest"
    }
    signingConfigs {
        if (key != null) create("release") {
            storeFile = file(key)
            storePassword = System.getenv("NOOR_KEYSTORE_PASSWORD")
            keyAlias = System.getenv("NOOR_KEY_ALIAS") ?: "noor"
            keyPassword = System.getenv("NOOR_KEYSTORE_PASSWORD")
        }
    }
    buildTypes {
        release {
            isMinifyEnabled = false
            // Without the release key the APK is signed with a throwaway one: fine for testing, but
            // a phone won't accept a version signed with another key as an update.
            signingConfig = signingConfigs.getByName(if (key != null) "release" else "debug")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}
