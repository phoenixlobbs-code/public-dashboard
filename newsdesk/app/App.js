import React, { useEffect, useState, useCallback } from 'react';
import { SafeAreaView, FlatList, Text, View, TouchableOpacity, Linking, RefreshControl, ScrollView, StyleSheet } from 'react-native';

// Point at your repo's raw feed (works for a public repo; use a tiny API/Worker for private)
const FEED_URL = 'https://raw.githubusercontent.com/phoenixlobbs-code/public-dashboard/main/newsdesk/data/feed.json';
const CATS = ['all','order_win','corporate_action','quarterly_results','macro','sector','govt_policy','management_change','mna_deal','fundraise_ipo','regulatory_legal','analyst_rating'];
const SENT = ['all','good','bad','neutral'];
const COLOR = { good: '#16a34a', bad: '#dc2626', neutral: '#6b7280' };
const label = s => s.replace(/_/g, ' ');
const ago = t => { const m = Math.max(1, Math.round((Date.now()/1000 - t)/60)); return m < 60 ? `${m}m` : m < 1440 ? `${Math.round(m/60)}h` : `${Math.round(m/1440)}d`; };

const Chips = ({ opts, value, set }) => (
  <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ flexGrow: 0 }}>
    {opts.map(o => (
      <TouchableOpacity key={o} onPress={() => set(o)} style={[s.chip, value === o && s.chipOn]}>
        <Text style={value === o && { color: '#fff' }}>{label(o)}</Text>
      </TouchableOpacity>))}
  </ScrollView>);

export default function App() {
  const [items, setItems] = useState([]); const [busy, setBusy] = useState(false);
  const [cat, setCat] = useState('all'); const [sent, setSent] = useState('all'); const [minImpact, setMin] = useState(1);
  const load = useCallback(async () => { setBusy(true);
    try { setItems((await (await fetch(FEED_URL + '?t=' + Date.now())).json()).items); } catch (e) {} setBusy(false); }, []);
  useEffect(() => { load(); const i = setInterval(load, 120000); return () => clearInterval(i); }, [load]);

  const shown = items.filter(i => (cat === 'all' || i.category === cat) && (sent === 'all' || i.sentiment === sent) && i.impact >= minImpact);
  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: '#f8fafc' }}>
      <Text style={s.h1}>India Stock News</Text>
      <Chips opts={CATS} value={cat} set={setCat} />
      <Chips opts={SENT} value={sent} set={setSent} />
      <TouchableOpacity onPress={() => setMin(minImpact === 1 ? 4 : 1)} style={[s.chip, minImpact === 4 && s.chipOn, { alignSelf: 'flex-start' }]}>
        <Text style={minImpact === 4 && { color: '#fff' }}>★ High impact only</Text></TouchableOpacity>
      <FlatList data={shown} keyExtractor={i => i.id} refreshControl={<RefreshControl refreshing={busy} onRefresh={load} />}
        ListEmptyComponent={<Text style={{ textAlign: 'center', marginTop: 40 }}>No news yet</Text>}
        renderItem={({ item: i }) => (
          <TouchableOpacity style={[s.card, { borderLeftColor: COLOR[i.sentiment] }]} onPress={() => Linking.openURL(i.url)}>
            <View style={s.row}>
              <Text style={[s.badge, { color: COLOR[i.sentiment] }]}>{i.sentiment.toUpperCase()}</Text>
              <Text style={s.meta}>{label(i.category)} · impact {i.impact}/5 · {ago(i.published)} · {i.source}</Text></View>
            <Text style={s.hl}>{i.highlight}</Text>
            <Text style={s.title}>{i.title}</Text>
            {!!i.tickers.length && <Text style={s.tick}>{i.tickers.join('  ')}</Text>}
          </TouchableOpacity>)} />
    </SafeAreaView>);
}
const s = StyleSheet.create({
  h1: { fontSize: 22, fontWeight: '700', margin: 12 },
  chip: { paddingHorizontal: 12, paddingVertical: 6, margin: 4, borderRadius: 16, backgroundColor: '#e2e8f0' }, chipOn: { backgroundColor: '#0f172a' },
  card: { backgroundColor: '#fff', margin: 8, padding: 12, borderRadius: 8, borderLeftWidth: 5 },
  row: { flexDirection: 'row', alignItems: 'center', gap: 8 }, badge: { fontWeight: '800', fontSize: 12 }, meta: { color: '#64748b', fontSize: 11, flexShrink: 1 },
  hl: { fontSize: 15, fontWeight: '600', marginTop: 6 }, title: { color: '#475569', marginTop: 4, fontSize: 12 }, tick: { marginTop: 6, color: '#0369a1', fontWeight: '700' },
});
