# React Native keyboards

- With `react-native-keyboard-controller`'s `KeyboardAwareScrollView`, prefer
  `mode="insets"` when a flex-based form has a bottom CTA that should remain
  below the keyboard. `mode="layout"` adds keyboard space to the layout and can
  collapse flexible spacers, pulling the CTA above the keyboard.
- In versions 1.18 and newer, `bottomOffset` is measured from the caret rather
  than the input border. Include the caret-to-border distance plus the desired
  visible keyboard gap when choosing it; for example, a 52 px single-line input
  may need about `bottomOffset={24}` to show roughly 8 px below its border.
- Keep static navigation headers outside the keyboard-aware scroll view. Put
  the scrollable form content inside it, and prefer the component's native
  focused-input handling over manual `KeyboardAvoidingView` offsets.
- Test in the iOS Simulator and the Android Emulator with the on-screen keyboard,
  as on a real phone. iOS Simulator: turn off I/O → Keyboard → Connect Hardware
  Keyboard (⇧⌘K). Android Emulator: set `hw.keyboard=no` for the AVD (Device
  Manager → Advanced Settings → uncheck Enable Keyboard Input), then cold boot it.
