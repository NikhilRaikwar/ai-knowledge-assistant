const { withAndroidManifest, AndroidConfig } = require("expo/config-plugins");

// Only a development build explicitly configured for LAN HTTP should set this.
module.exports = ({ config }) => withAndroidManifest(config, (result) => {
  const app = AndroidConfig.Manifest.getMainApplicationOrThrow(result.modResults);
  app.$["android:usesCleartextTraffic"] = process.env.ANDROID_ALLOW_CLEARTEXT === "1" ? "true" : "false";
  return result;
});
