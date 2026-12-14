# Build-host helpers run as the build user. Avoid privileged modes during
# native installation on sandboxed runners. Target packages keep their modes.
EXTRA_OEMAKE:append:class-native = " suidperms=0755 sgidperms=0755"
