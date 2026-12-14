using System;

namespace ApuntaYPaga.Ar
{
    public sealed class HostedAnchor
    {
        public HostedAnchor(string anchorId, string lugarId)
        {
            if (string.IsNullOrWhiteSpace(anchorId))
                throw new ArgumentException("A cloud anchor ID is required.", nameof(anchorId));
            if (string.IsNullOrWhiteSpace(lugarId))
                throw new ArgumentException("A lugar ID is required.", nameof(lugarId));

            AnchorId = anchorId;
            LugarId = lugarId;
        }

        public string AnchorId { get; }
        public string LugarId { get; }

        public static int ClampTtlDays(int days) => Math.Clamp(days, 1, 365);

        public static int GetHostingTtlDays(int days, bool usesApiKey) => usesApiKey ? 1 : ClampTtlDays(days);
    }
}
