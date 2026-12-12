import { Ionicons } from '@expo/vector-icons';
import { StyleSheet, Text, View } from 'react-native';

import { colors } from '@/theme';

type Props = {
  initials: string;
  tint: string;
  size?: number;
  // Photos stay hidden until both people say hi. For now there are no photos at all,
  // so a hidden avatar is initials on a soft colour with a small lock.
  hidden?: boolean;
};

export function Avatar({ initials, tint, size = 48, hidden = false }: Props) {
  return (
    <View
      style={[
        styles.circle,
        { width: size, height: size, borderRadius: size / 2, backgroundColor: tint },
      ]}
      accessibilityLabel={hidden ? 'Photo hidden until you both say hi' : undefined}
    >
      <Text style={[styles.initials, { fontSize: size * 0.36 }]}>{initials}</Text>
      {hidden && (
        <View style={styles.lock}>
          <Ionicons name="lock-closed" size={Math.max(10, size * 0.2)} color={colors.inkSoft} />
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  circle: { alignItems: 'center', justifyContent: 'center' },
  initials: { color: colors.ink, fontWeight: '700' },
  lock: {
    position: 'absolute',
    right: -2,
    bottom: -2,
    backgroundColor: colors.surface,
    borderRadius: 999,
    padding: 3,
    borderWidth: 1,
    borderColor: colors.line,
  },
});
