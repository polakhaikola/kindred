import { StyleSheet, Text, View } from 'react-native';

import { Avatar } from '@/components/Avatar';
import { ComingSoon } from '@/components/ComingSoon';
import { people } from '@/data/mock';
import { useSession } from '@/lib/session';
import { colors, font, space } from '@/theme';

export default function ChatsScreen() {
  const { saidHi } = useSession();
  const waiting = people.filter((p) => saidHi.includes(p.id));

  return (
    <ComingSoon
      title="Chats"
      icon="chatbubbles-outline"
      text="Chat with Kin's icebreakers is coming next. Photos unlock once you've both said hi."
    >
      {waiting.length > 0 ? (
        <View style={styles.list}>
          <Text style={styles.heading}>Waiting for them to say hi back</Text>
          {waiting.map((p) => (
            <View key={p.id} style={styles.row}>
              <Avatar initials={p.initials} tint={p.tint} size={36} hidden />
              <Text style={styles.name}>{p.name}</Text>
            </View>
          ))}
        </View>
      ) : null}
    </ComingSoon>
  );
}

const styles = StyleSheet.create({
  list: { alignSelf: 'stretch', gap: space.md, marginTop: space.lg },
  heading: { fontSize: font.small, fontWeight: '700', color: colors.muted },
  row: { flexDirection: 'row', alignItems: 'center', gap: space.md },
  name: { fontSize: font.body, color: colors.ink, fontWeight: '600' },
});
